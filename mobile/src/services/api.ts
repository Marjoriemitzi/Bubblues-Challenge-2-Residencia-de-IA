import * as SecureStore from 'expo-secure-store'
import type {
  Coordinates,
  InterpretedIntent,
  MemberProfile,
  ScheduledMeeting,
  VerifiedVenue,
} from '../types/bubblesData'

export const API_BASE_URL = (
  process.env.EXPO_PUBLIC_API_BASE_URL ?? 'http://localhost:8000/api'
).replace(/\/$/, '')

const AUTH_TOKEN_KEY = 'bubbles_auth_token'

async function getAuthToken(): Promise<string | null> {
  try {
    return await SecureStore.getItemAsync(AUTH_TOKEN_KEY)
  } catch {
    return null
  }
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
    throw new Error(`Erro na API (${response.status}): ${response.statusText}`)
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

export function joinPairingSlot(placeId: string, activity: string): Promise<ScheduledMeeting> {
  return requestJson<ScheduledMeeting>('/meetings/slots', {
    method: 'POST',
    body: JSON.stringify({ placeId, activity }),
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

export function cancelEarly(meetingId: string): Promise<void> {
  return requestJson<void>(`/meetings/${meetingId}/cancel-early`, {
    method: 'POST',
  })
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
): Promise<void> {
  return requestJson<void>(`/meetings/${meetingId}/feedback`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function registerPushToken(token: string): Promise<void> {
  try {
    await requestJson<void>('/devices/push-token', {
      method: 'POST',
      body: JSON.stringify({ token }),
    })
  } catch {
    // Registro de token é opcional quando o backend não expõe o endpoint em ambiente local
  }
}
