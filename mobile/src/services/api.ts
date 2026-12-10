import { Platform } from 'react-native'
import * as SecureStore from 'expo-secure-store'
import type {
  Coordinates,
  InterpretedIntent,
  MemberProfile,
  RecommendationsResult,
  ScheduledMeeting,
  VerifiedVenue,
} from '../types/bubblesData'

export const API_BASE_URL = (
  process.env.EXPO_PUBLIC_API_BASE_URL ?? 'http://localhost:8000/api'
).replace(/\/$/, '')

const AUTH_TOKEN_KEY = 'bubbles_auth_token'

/** Erro HTTP da API com o `detail` do FastAPI já extraído para exibição. */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

// ---------------------------------------------------------------------------
// Token de sessão: SecureStore no iOS/Android; localStorage no Expo Web
// (SecureStore não existe no navegador, e os testes E2E rodam via Expo Web).
// ---------------------------------------------------------------------------

function webStorage(): Storage | null {
  return Platform.OS === 'web' && typeof globalThis.localStorage !== 'undefined'
    ? globalThis.localStorage
    : null
}

/** Storage seguro multiplataforma (SecureStore no nativo, localStorage no web). */
export async function secureGet(key: string): Promise<string | null> {
  try {
    const web = webStorage()
    if (web) return web.getItem(key)
    return await SecureStore.getItemAsync(key)
  } catch {
    return null
  }
}

export async function secureSet(key: string, value: string): Promise<void> {
  const web = webStorage()
  if (web) {
    web.setItem(key, value)
    return
  }
  await SecureStore.setItemAsync(key, value)
}

export async function secureDelete(key: string): Promise<void> {
  try {
    const web = webStorage()
    if (web) {
      web.removeItem(key)
      return
    }
    await SecureStore.deleteItemAsync(key)
  } catch {
    // Ignora indisponibilidade do storage seguro
  }
}

export function getAuthToken(): Promise<string | null> {
  return secureGet(AUTH_TOKEN_KEY)
}

export function setAuthToken(token: string): Promise<void> {
  return secureSet(AUTH_TOKEN_KEY, token)
}

export function clearAuthToken(): Promise<void> {
  return secureDelete(AUTH_TOKEN_KEY)
}

type UnauthorizedHandler = () => void
let onUnauthorized: UnauthorizedHandler | null = null

/** Registrado pelo AppContext: encerra a sessão quando a API responde 401 com token enviado. */
export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  onUnauthorized = handler
}

async function extractDetail(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown }
    if (typeof body.detail === 'string') return body.detail
    if (Array.isArray(body.detail) && body.detail.length > 0) {
      const first = body.detail[0] as { msg?: string }
      if (first?.msg) return first.msg
    }
  } catch {
    // Corpo não-JSON
  }
  return `Erro na API (${response.status})`
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const token = await getAuthToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      ...headers,
      ...(init?.headers as Record<string, string> | undefined),
    },
  })

  if (!response.ok) {
    if (response.status === 401 && token) {
      await clearAuthToken()
      onUnauthorized?.()
    }
    throw new ApiError(response.status, await extractDetail(response))
  }

  if (response.status === 204) {
    return undefined as T
  }

  const text = await response.text()
  if (!text) {
    return undefined as T
  }
  return JSON.parse(text) as T
}

// ---------------------------------------------------------------------------
// Autenticação e Perfil Base (/api/auth/*, /api/profile)
// ---------------------------------------------------------------------------

export interface AuthResponse {
  accessToken: string
  tokenType: string
  memberId: string
  email: string
  profile: MemberProfile
}

export async function signupRequest(payload: {
  name: string
  email: string
  password: string
  birthdate?: string
}): Promise<AuthResponse> {
  const auth = await requestJson<AuthResponse>('/auth/signup', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
  await setAuthToken(auth.accessToken)
  return auth
}

export async function loginRequest(email: string, password: string): Promise<AuthResponse> {
  const auth = await requestJson<AuthResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
  await setAuthToken(auth.accessToken)
  return auth
}

export function forgotPasswordRequest(
  email: string,
): Promise<{ message: string; devResetToken?: string | null }> {
  return requestJson('/auth/forgot-password', {
    method: 'POST',
    body: JSON.stringify({ email }),
  })
}

export function resetPasswordRequest(token: string, newPassword: string): Promise<{ message: string }> {
  return requestJson('/auth/reset-password', {
    method: 'POST',
    body: JSON.stringify({ token, newPassword }),
  })
}

export function fetchProfile(): Promise<MemberProfile> {
  return requestJson<MemberProfile>('/profile')
}

/** Campos editáveis do Perfil Base (espelha ProfileUpdateRequest do backend). */
export type ProfileUpdate = Partial<
  Pick<
    MemberProfile,
    | 'name'
    | 'region'
    | 'maxRadiusKm'
    | 'interests'
    | 'sociability'
    | 'conversationStyle'
    | 'frequency'
    | 'wheelchairRequired'
    | 'noiseTolerance'
    | 'largeText'
  >
>

export function updateProfileRequest(updates: ProfileUpdate): Promise<MemberProfile> {
  return requestJson<MemberProfile>('/profile', {
    method: 'PUT',
    body: JSON.stringify(updates),
  })
}

// ---------------------------------------------------------------------------
// Entrada por voz (/api/intent/transcribe) — Whisper local no servidor.
// O áudio só serve para interpretar o pedido e é apagado após a transcrição (RNF02).
// ---------------------------------------------------------------------------

function audioFileName(mimeType: string, uri: string): string {
  const fromUri = uri.split('?')[0].match(/\.(m4a|mp4|aac|3gp|caf|webm|ogg|wav|mp3)$/i)?.[1]
  if (fromUri) return `pedido.${fromUri.toLowerCase()}`
  if (mimeType.includes('webm')) return 'pedido.webm'
  if (mimeType.includes('ogg')) return 'pedido.ogg'
  if (mimeType.includes('wav')) return 'pedido.wav'
  return 'pedido.m4a'
}

export async function transcribeAudio(uri: string): Promise<{ text: string; durationMs: number }> {
  const form = new FormData()
  if (Platform.OS === 'web') {
    // No navegador o expo-audio devolve uma URL blob: (MediaRecorder, normalmente webm/opus)
    const blob = await (await fetch(uri)).blob()
    form.append('audio', blob, audioFileName(blob.type, uri))
  } else {
    const name = audioFileName('', uri)
    const type = name.endsWith('.3gp') ? 'audio/3gpp' : name.endsWith('.caf') ? 'audio/x-caf' : 'audio/m4a'
    // React Native envia o arquivo local a partir do objeto { uri, name, type }
    form.append('audio', { uri, name, type } as unknown as Blob)
  }

  const token = await getAuthToken()
  const response = await fetch(`${API_BASE_URL}/intent/transcribe`, {
    method: 'POST',
    // Sem Content-Type: o fetch define o boundary do multipart
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    body: form,
  })
  if (!response.ok) {
    throw new ApiError(response.status, await extractDetail(response))
  }
  return (await response.json()) as { text: string; durationMs: number }
}

// ---------------------------------------------------------------------------
// Descoberta (/api/intent, /api/recommendations*)
// ---------------------------------------------------------------------------

export function interpretIntent(rawText: string, profile: MemberProfile): Promise<InterpretedIntent> {
  return requestJson<InterpretedIntent>('/intent', {
    method: 'POST',
    body: JSON.stringify({ rawText, profile }),
  })
}

export function fetchRecommendations(
  intent: InterpretedIntent,
  pageOffset = 0,
  coordinates?: Coordinates | null,
): Promise<VerifiedVenue[]> {
  return requestJson<VerifiedVenue[]>('/recommendations', {
    method: 'POST',
    body: JSON.stringify({
      intent,
      pageOffset,
      ...(coordinates ? { coordinates } : {}),
    }),
  })
}

/** v2: cards + destaque do agente de grupo + resposta do agente de comunicação. */
export function fetchRecommendationsV2(
  intent: InterpretedIntent,
  pageOffset = 0,
  coordinates?: Coordinates | null,
  interests: string[] = [],
): Promise<RecommendationsResult> {
  return requestJson<RecommendationsResult>('/recommendations/v2', {
    method: 'POST',
    body: JSON.stringify({
      intent,
      pageOffset,
      interests,
      ...(coordinates ? { coordinates } : {}),
    }),
  })
}

export function fetchZeroTurnRecommendations(
  profile: MemberProfile,
  coordinates?: Coordinates | null,
): Promise<VerifiedVenue[]> {
  return requestJson<VerifiedVenue[]>('/recommendations/zero-turn', {
    method: 'POST',
    body: JSON.stringify({
      profile,
      ...(coordinates ? { coordinates } : {}),
    }),
  })
}

// ---------------------------------------------------------------------------
// Encontros (/api/meetings*)
// ---------------------------------------------------------------------------

export function fetchMeetings(): Promise<ScheduledMeeting[]> {
  return requestJson<ScheduledMeeting[]>('/meetings')
}

export function joinPairingSlot(
  placeId: string,
  activity: string,
  venue?: VerifiedVenue,
): Promise<ScheduledMeeting> {
  return requestJson<ScheduledMeeting>('/meetings/slots', {
    method: 'POST',
    body: JSON.stringify({ placeId, activity, ...(venue ? { venue } : {}) }),
  })
}

export function confirmCheckin(
  meetingId: string,
  coordinates?: Coordinates | null,
): Promise<ScheduledMeeting> {
  return requestJson<ScheduledMeeting>(`/meetings/${meetingId}/checkin`, {
    method: 'POST',
    body: JSON.stringify(coordinates ? { coordinates } : {}),
  })
}

export function cancelEarly(meetingId: string): Promise<ScheduledMeeting> {
  return requestJson<ScheduledMeeting>(`/meetings/${meetingId}/cancel-early`, {
    method: 'POST',
  })
}

export interface FeedbackResult {
  message: string
  meeting: ScheduledMeeting
  updatedAppRating?: number | null
  commitmentPoints: number
  accountStatus: MemberProfile['accountStatus']
}

export function submitFeedback(
  meetingId: string,
  payload: {
    satisfaction: number
    safety: number
    attendedCount: number
    incident?: string
    comment?: string
    meetAgain?: boolean
  },
): Promise<FeedbackResult> {
  return requestJson<FeedbackResult>(`/meetings/${meetingId}/feedback`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

// ---------------------------------------------------------------------------
// Dispositivos (/api/devices/push-token) — exige sessão autenticada
// ---------------------------------------------------------------------------

export async function registerPushToken(token: string): Promise<void> {
  const platform = Platform.OS === 'ios' || Platform.OS === 'android' || Platform.OS === 'web'
    ? Platform.OS
    : 'unknown'
  try {
    await requestJson<void>('/devices/push-token', {
      method: 'POST',
      body: JSON.stringify({ token, platform }),
    })
  } catch {
    // Registro de push é best-effort: não deve bloquear o uso do app
  }
}
