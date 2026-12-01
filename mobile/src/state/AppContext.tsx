import AsyncStorage from '@react-native-async-storage/async-storage'
import * as SecureStore from 'expo-secure-store'
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import {
  cancelEarly,
  confirmCheckin,
  fetchRecommendations,
  fetchZeroTurnRecommendations,
  interpretIntent,
  joinPairingSlot,
  registerPushToken,
  submitFeedback,
} from '../services/api'
import {
  configureNotificationHandler,
  registerForPushNotifications,
  requestUserCoordinates,
} from '../services/nativeFeatures'
import {
  EMPTY_MEMBER_PROFILE,
  makeInitials,
  type Coordinates,
  type InterpretedIntent,
  type MemberProfile,
  type ScheduledMeeting,
  type VerifiedVenue,
} from '../types/bubblesData'

const PROFILE_STORAGE_KEY = '@bubbles/profile'
const MEETINGS_STORAGE_KEY = '@bubbles/meetings'
const SESSION_EMAIL_KEY = 'bubbles_session_email'

export type LegalTab = 'terms' | 'privacy'
export type EnterPairingResult = 'confirmed' | 'pairing' | 'suspended' | 'error'

interface AppContextValue {
  ready: boolean
  profile: MemberProfile
  sessionEmail: string | null
  requestText: string
  intent: InterpretedIntent | null
  recommendedVenues: VerifiedVenue[]
  zeroTurnVenues: VerifiedVenue[]
  venuePageOffset: number
  meetings: ScheduledMeeting[]
  activeMeeting: ScheduledMeeting | null
  nextUpcomingMeeting: ScheduledMeeting | null
  userCoordinates: Coordinates | null
  legalTab: LegalTab | null
  showNotifications: boolean
  toast: string | null
  loading: boolean
  notify: (msg: string) => void
  dismissToast: () => void
  openLegal: (tab: LegalTab) => void
  closeLegal: () => void
  toggleNotifications: () => void
  closeNotifications: () => void
  setRequestText: (value: string) => void
  setIntent: (intent: InterpretedIntent | null) => void
  updateProfile: (next: MemberProfile) => void
  patchProfile: (updates: Partial<MemberProfile>) => void
  signIn: (email: string) => Promise<void>
  signUp: (name: string, email: string) => Promise<void>
  signOut: () => Promise<void>
  refreshLocation: () => Promise<Coordinates | null>
  refreshZeroTurn: () => Promise<void>
  submitRequest: () => Promise<'ok' | 'error'>
  loadRecommendations: (offset?: number) => Promise<'ok' | 'error'>
  enterPairingSlot: (venue: VerifiedVenue, activityLabel?: string) => Promise<EnterPairingResult>
  toggleCheckin: () => Promise<void>
  completeFeedback: (
    satisfaction: number,
    safety: number,
    attendedCount: number,
    incident?: string,
    comment?: string,
    meetAgain?: boolean,
  ) => Promise<boolean>
  cancelMeetingEarly: () => Promise<boolean>
  selectMeeting: (id: string) => void
}

const AppContext = createContext<AppContextValue | null>(null)

export function AppProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false)
  const [profile, setProfile] = useState<MemberProfile>(EMPTY_MEMBER_PROFILE)
  const [sessionEmail, setSessionEmail] = useState<string | null>(null)
  // RNF02 (LGPD): requestText permanece apenas em memória, nunca é persistido em storage
  const [requestText, setRequestText] = useState('')
  const [intent, setIntent] = useState<InterpretedIntent | null>(null)
  const [recommendedVenues, setRecommendedVenues] = useState<VerifiedVenue[]>([])
  const [zeroTurnVenues, setZeroTurnVenues] = useState<VerifiedVenue[]>([])
  const [venuePageOffset, setVenuePageOffset] = useState(0)
  const [meetings, setMeetings] = useState<ScheduledMeeting[]>([])
  const [activeMeetingId, setActiveMeetingId] = useState<string | null>(null)
  const [userCoordinates, setUserCoordinates] = useState<Coordinates | null>(null)
  const [legalTab, setLegalTab] = useState<LegalTab | null>(null)
  const [showNotifications, setShowNotifications] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const notify = useCallback((msg: string) => {
    setToast(msg)
  }, [])

  const dismissToast = useCallback(() => {
    setToast(null)
  }, [])

  useEffect(() => {
    configureNotificationHandler()
    let mounted = true

    async function hydrate() {
      try {
        const [savedProfile, savedMeetings, savedEmail] = await Promise.all([
          AsyncStorage.getItem(PROFILE_STORAGE_KEY),
          AsyncStorage.getItem(MEETINGS_STORAGE_KEY),
          SecureStore.getItemAsync(SESSION_EMAIL_KEY).catch(() => null),
        ])
        if (!mounted) return
        if (savedProfile) {
          setProfile({ ...EMPTY_MEMBER_PROFILE, ...(JSON.parse(savedProfile) as Partial<MemberProfile>) })
        }
        if (savedMeetings) {
          const parsed = JSON.parse(savedMeetings) as ScheduledMeeting[]
          setMeetings(parsed)
          if (parsed[0]) setActiveMeetingId(parsed[0].id)
        }
        if (savedEmail) {
          setSessionEmail(savedEmail)
        }
      } catch {
        // Segue com estado inicial limpo caso o storage falhe
      } finally {
        if (mounted) setReady(true)
      }
    }

    hydrate()

    registerForPushNotifications().then((token) => {
      if (token) {
        registerPushToken(token)
      }
    })

    return () => {
      mounted = false
    }
  }, [])

  useEffect(() => {
    if (!ready) return
    AsyncStorage.setItem(PROFILE_STORAGE_KEY, JSON.stringify(profile)).catch(() => {})
  }, [profile, ready])

  useEffect(() => {
    if (!ready) return
    AsyncStorage.setItem(MEETINGS_STORAGE_KEY, JSON.stringify(meetings)).catch(() => {})
  }, [meetings, ready])

  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(null), 3200)
    return () => clearTimeout(timer)
  }, [toast])

  const activeMeeting = meetings.find((m) => m.id === activeMeetingId) ?? meetings[0] ?? null
  const nextUpcomingMeeting =
    meetings.find((m) => m.status === 'confirmado' || m.status === 'em_formacao') ?? null

  const updateProfile = useCallback((next: MemberProfile) => {
    setProfile(next)
  }, [])

  const patchProfile = useCallback((updates: Partial<MemberProfile>) => {
    setProfile((curr) => ({ ...curr, ...updates }))
  }, [])

  const signIn = useCallback(async (email: string) => {
    const cleanEmail = email.trim()
    const localName = cleanEmail.split('@')[0] || ''
    setSessionEmail(cleanEmail)
    setProfile((curr) => ({
      ...curr,
      name: curr.name || localName,
      initials: makeInitials(curr.name || localName),
    }))
    try {
      await SecureStore.setItemAsync(SESSION_EMAIL_KEY, cleanEmail)
    } catch {
      // Ignora indisponibilidade de SecureStore em web/testes
    }
  }, [])

  const signUp = useCallback(async (name: string, email: string) => {
    const cleanName = name.trim()
    const cleanEmail = email.trim()
    setSessionEmail(cleanEmail)
    setProfile((curr) => ({
      ...curr,
      name: cleanName,
      initials: makeInitials(cleanName),
    }))
    try {
      await SecureStore.setItemAsync(SESSION_EMAIL_KEY, cleanEmail)
    } catch {
      // Ignora indisponibilidade de SecureStore
    }
  }, [])

  const signOut = useCallback(async () => {
    setSessionEmail(null)
    setProfile(EMPTY_MEMBER_PROFILE)
    setRequestText('')
    setIntent(null)
    setRecommendedVenues([])
    try {
      await SecureStore.deleteItemAsync(SESSION_EMAIL_KEY)
    } catch {
      // Ignora indisponibilidade de SecureStore
    }
  }, [])

  const refreshLocation = useCallback(async () => {
    const coords = await requestUserCoordinates()
    if (coords) {
      setUserCoordinates(coords)
    }
    return coords
  }, [])

  const refreshZeroTurn = useCallback(async () => {
    try {
      const coords = userCoordinates ?? (await requestUserCoordinates())
      if (coords && !userCoordinates) {
        setUserCoordinates(coords)
      }
      const venues = await fetchZeroTurnRecommendations(profile, coords)
      setZeroTurnVenues(venues)
    } catch {
      setZeroTurnVenues([])
    }
  }, [profile, userCoordinates])

  const submitRequest = useCallback(async (): Promise<'ok' | 'error'> => {
    setLoading(true)
    try {
      const parsed = await interpretIntent(requestText, profile)
      setIntent(parsed)
      setVenuePageOffset(0)
      return 'ok'
    } catch {
      notify('Não foi possível interpretar o pedido: conecte o backend da API.')
      return 'error'
    } finally {
      setLoading(false)
    }
  }, [requestText, profile, notify])

  const loadRecommendations = useCallback(
    async (offset = 0): Promise<'ok' | 'error'> => {
      if (!intent) return 'error'
      setLoading(true)
      try {
        const venues = await fetchRecommendations(intent, offset, userCoordinates)
        setRecommendedVenues(venues)
        setVenuePageOffset(offset)
        return 'ok'
      } catch {
        setRecommendedVenues([])
        notify('Não foi possível buscar recomendações: conecte o backend da API.')
        return 'error'
      } finally {
        setLoading(false)
      }
    },
    [intent, userCoordinates, notify],
  )

  const enterPairingSlot = useCallback(
    async (venue: VerifiedVenue, activityLabel?: string): Promise<EnterPairingResult> => {
      if (profile.accountStatus === 'suspenso_temporario') {
        notify('Sua conta está pausada por No-Show. Verifique seu status na aba Perfil.')
        return 'suspended'
      }
      setLoading(true)
      try {
        const created = await joinPairingSlot(
          venue.placeId,
          activityLabel || intent?.activity || venue.vibe,
        )
        setMeetings((prev) => [created, ...prev])
        setActiveMeetingId(created.id)
        return created.status === 'confirmado' ? 'confirmed' : 'pairing'
      } catch {
        notify('Não foi possível entrar no Slot de Pareamento: conecte o backend da API.')
        return 'error'
      } finally {
        setLoading(false)
      }
    },
    [profile.accountStatus, intent?.activity, notify],
  )

  const toggleCheckin = useCallback(async () => {
    if (!activeMeeting) return
    setLoading(true)
    try {
      const coords = (await requestUserCoordinates()) ?? userCoordinates
      if (coords) setUserCoordinates(coords)
      const updated = await confirmCheckin(activeMeeting.id, coords)
      setMeetings((prev) => prev.map((m) => (m.id === updated.id ? updated : m)))
      notify('Check-in Final atualizado!')
    } catch {
      notify('Não foi possível confirmar o Check-in Final: conecte o backend da API.')
    } finally {
      setLoading(false)
    }
  }, [activeMeeting, userCoordinates, notify])

  const completeFeedback = useCallback(
    async (
      satisfaction: number,
      safety: number,
      attendedCount: number,
      incident?: string,
      comment?: string,
      meetAgain?: boolean,
    ): Promise<boolean> => {
      if (!activeMeeting) return false
      setLoading(true)
      try {
        await submitFeedback(activeMeeting.id, {
          satisfaction,
          safety,
          attendedCount,
          incident,
          comment,
          meetAgain,
        })
        setMeetings((prev) =>
          prev.map((m) =>
            m.id === activeMeeting.id
              ? { ...m, status: 'concluido', satisfaction, safety, safetyIncident: incident }
              : m,
          ),
        )
        notify('Avaliação enviada! Obrigado por contribuir com a comunidade.')
        return true
      } catch {
        notify('Não foi possível enviar a avaliação: conecte o backend da API.')
        return false
      } finally {
        setLoading(false)
      }
    },
    [activeMeeting, notify],
  )

  const cancelMeetingEarly = useCallback(async (): Promise<boolean> => {
    if (!activeMeeting) return false
    setLoading(true)
    try {
      await cancelEarly(activeMeeting.id)
      setMeetings((prev) =>
        prev.map((m) => (m.id === activeMeeting.id ? { ...m, status: 'cancelado' } : m)),
      )
      notify('Desistência prévia registrada sem penalidade de compromisso.')
      return true
    } catch {
      notify('Não foi possível registrar a desistência prévia: conecte o backend da API.')
      return false
    } finally {
      setLoading(false)
    }
  }, [activeMeeting, notify])

  return (
    <AppContext.Provider
      value={{
        ready,
        profile,
        sessionEmail,
        requestText,
        intent,
        recommendedVenues,
        zeroTurnVenues,
        venuePageOffset,
        meetings,
        activeMeeting,
        nextUpcomingMeeting,
        userCoordinates,
        legalTab,
        showNotifications,
        toast,
        loading,
        notify,
        dismissToast,
        openLegal: (tab) => setLegalTab(tab),
        closeLegal: () => setLegalTab(null),
        toggleNotifications: () => setShowNotifications((o) => !o),
        closeNotifications: () => setShowNotifications(false),
        setRequestText,
        setIntent,
        updateProfile,
        patchProfile,
        signIn,
        signUp,
        signOut,
        refreshLocation,
        refreshZeroTurn,
        submitRequest,
        loadRecommendations,
        enterPairingSlot,
        toggleCheckin,
        completeFeedback,
        cancelMeetingEarly,
        selectMeeting: setActiveMeetingId,
      }}
    >
      {children}
    </AppContext.Provider>
  )
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext)
  if (!ctx) {
    throw new Error('useApp deve ser utilizado dentro de AppProvider')
  }
  return ctx
}
