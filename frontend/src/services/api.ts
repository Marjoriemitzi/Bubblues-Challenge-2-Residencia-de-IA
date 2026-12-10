import type {
  InterpretedIntent,
  MemberProfile,
  RecommendationsResult,
  ScheduledMeeting,
  VerifiedVenue,
} from '../data/bubblesData'

// Em produção o web é servido pelo mesmo domínio da API (Caddy): '/api' basta.
// Em dev, o proxy do Vite encaminha '/api' para localhost:8000.
const API_BASE_URL = ((import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '/api').replace(/\/$/, '')

const AUTH_TOKEN_KEY = 'bubbles_auth_token'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export function getAuthToken(): string | null {
  try {
    return window.localStorage.getItem(AUTH_TOKEN_KEY)
  } catch {
    return null
  }
}

function setAuthToken(token: string): void {
  window.localStorage.setItem(AUTH_TOKEN_KEY, token)
}

export function clearAuthToken(): void {
  try {
    window.localStorage.removeItem(AUTH_TOKEN_KEY)
  } catch {
    // localStorage indisponível (modo privado restrito)
  }
}

let onUnauthorized: (() => void) | null = null

export function setUnauthorizedHandler(handler: (() => void) | null): void {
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
  const token = getAuthToken()
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...((init?.headers as Record<string, string> | undefined) ?? {}),
    },
  })
  if (!response.ok) {
    if (response.status === 401 && token) {
      clearAuthToken()
      onUnauthorized?.()
    }
    throw new ApiError(response.status, await extractDetail(response))
  }
  const text = await response.text()
  return (text ? JSON.parse(text) : undefined) as T
}

// --- Autenticação e Perfil Base -------------------------------------------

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
  setAuthToken(auth.accessToken)
  return auth
}

export async function loginRequest(email: string, password: string): Promise<AuthResponse> {
  const auth = await requestJson<AuthResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
  setAuthToken(auth.accessToken)
  return auth
}

export function forgotPasswordRequest(email: string): Promise<{ message: string }> {
  return requestJson('/auth/forgot-password', {
    method: 'POST',
    body: JSON.stringify({ email }),
  })
}

export function fetchProfile(): Promise<MemberProfile> {
  return requestJson<MemberProfile>('/profile')
}

const PROFILE_UPDATE_FIELDS = [
  'name',
  'region',
  'maxRadiusKm',
  'interests',
  'sociability',
  'conversationStyle',
  'frequency',
  'wheelchairRequired',
  'noiseTolerance',
  'largeText',
] as const

export function updateProfileRequest(profile: MemberProfile): Promise<MemberProfile> {
  const body: Record<string, unknown> = {}
  for (const key of PROFILE_UPDATE_FIELDS) body[key] = profile[key]
  return requestJson<MemberProfile>('/profile', {
    method: 'PUT',
    body: JSON.stringify(body),
  })
}

// --- Descoberta -------------------------------------------------------------

/**
 * Pedido falado → Whisper local no servidor → texto.
 * O áudio só serve para interpretar o pedido e é apagado após a transcrição (RNF02).
 */
export async function transcribeAudio(audio: Blob): Promise<{ text: string; durationMs: number }> {
  const type = audio.type || 'audio/webm'
  const ext = type.includes('ogg') ? 'ogg' : type.includes('mp4') || type.includes('m4a') ? 'm4a' : type.includes('wav') ? 'wav' : 'webm'
  const form = new FormData()
  form.append('audio', audio, `pedido.${ext}`)
  const token = getAuthToken()
  const response = await fetch(`${API_BASE_URL}/intent/transcribe`, {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    body: form,
  })
  if (!response.ok) {
    throw new ApiError(response.status, await extractDetail(response))
  }
  return (await response.json()) as { text: string; durationMs: number }
}

export function interpretIntent(rawText: string, profile: MemberProfile): Promise<InterpretedIntent> {
  return requestJson<InterpretedIntent>('/intent', {
    method: 'POST',
    body: JSON.stringify({ rawText, profile }),
  })
}

export function fetchRecommendations(
  intent: InterpretedIntent,
  pageOffset = 0,
): Promise<VerifiedVenue[]> {
  return requestJson<VerifiedVenue[]>('/recommendations', {
    method: 'POST',
    body: JSON.stringify({ intent, pageOffset }),
  })
}

/** v2: cards + destaque do agente de grupo + resposta do agente de comunicação. */
export function fetchRecommendationsV2(
  intent: InterpretedIntent,
  pageOffset = 0,
  interests: string[] = [],
): Promise<RecommendationsResult> {
  return requestJson<RecommendationsResult>('/recommendations/v2', {
    method: 'POST',
    body: JSON.stringify({ intent, pageOffset, interests }),
  })
}

export function fetchZeroTurnRecommendations(profile: MemberProfile): Promise<VerifiedVenue[]> {
  return requestJson<VerifiedVenue[]>('/recommendations/zero-turn', {
    method: 'POST',
    body: JSON.stringify({ profile }),
  })
}

// --- Encontros --------------------------------------------------------------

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

export function confirmCheckin(meetingId: string): Promise<ScheduledMeeting> {
  return requestJson<ScheduledMeeting>(`/meetings/${meetingId}/checkin`, {
    method: 'POST',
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
  commitmentPoints: number
  accountStatus: MemberProfile['accountStatus']
}

export function submitFeedback(
  meetingId: string,
  payload: { satisfaction: number; safety: number; attendedCount: number; incident?: string },
): Promise<FeedbackResult> {
  return requestJson<FeedbackResult>(`/meetings/${meetingId}/feedback`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
