import AsyncStorage from '@react-native-async-storage/async-storage'
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import {
  ApiError,
  cancelEarly,
  clearAuthToken,
  confirmCheckin,
  fetchMeetings,
  fetchProfile,
  fetchRecommendationsV2,
  fetchZeroTurnRecommendations,
  forgotPasswordRequest,
  getAuthToken,
  interpretIntent,
  joinPairingSlot,
  loginRequest,
  registerPushToken,
  secureDelete,
  secureGet,
  secureSet,
  setUnauthorizedHandler,
  signupRequest,
  submitFeedback,
  updateProfileRequest,
  type ProfileUpdate,
} from '../services/api'
import {
  configureNotificationHandler,
  registerForPushNotifications,
  requestUserCoordinates,
} from '../services/nativeFeatures'
import {
  EMPTY_MEMBER_PROFILE,
  type Coordinates,
  type InterpretedIntent,
  type MemberProfile,
  type RecommendationsResult,
  type ScheduledMeeting,
  type VerifiedVenue,
} from '../types/bubblesData'

const PROFILE_STORAGE_KEY = '@bubbles/profile'
const MEETINGS_STORAGE_KEY = '@bubbles/meetings'
const SESSION_EMAIL_KEY = 'bubbles_session_email'

export type LegalTab = 'terms' | 'privacy'
export type EnterPairingResult = 'confirmed' | 'pairing' | 'suspended' | 'error'
/** `null` em caso de sucesso; caso contrário, a mensagem de erro pronta para exibição. */
export type AuthResult = string | null

const PROFILE_UPDATE_FIELDS: (keyof ProfileUpdate)[] = [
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
]

function pickProfileUpdate(profile: MemberProfile): ProfileUpdate {
  const out: Record<string, unknown> = {}
  for (const key of PROFILE_UPDATE_FIELDS) out[key] = profile[key]
  return out as ProfileUpdate
}

function describeError(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message
  return fallback
}

interface AppContextValue {
  ready: boolean
  profile: MemberProfile
  sessionEmail: string | null
  requestText: string
  intent: InterpretedIntent | null
  recommendedVenues: VerifiedVenue[]
  /** Resposta do agente de comunicação e destaque do agente de grupo (v2). */
  groupInsight: Omit<RecommendationsResult, 'venues'>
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
  signIn: (email: string, password: string) => Promise<AuthResult>
  signUp: (name: string, email: string, password: string, birthdate?: string) => Promise<AuthResult>
  requestPasswordReset: (email: string) => Promise<boolean>
  signOut: () => Promise<void>
  refreshMeetings: () => Promise<void>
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
  const [groupInsight, setGroupInsight] = useState<Omit<RecommendationsResult, 'venues'>>({})
  const [zeroTurnVenues, setZeroTurnVenues] = useState<VerifiedVenue[]>([])
  const [venuePageOffset, setVenuePageOffset] = useState(0)
  const [meetings, setMeetings] = useState<ScheduledMeeting[]>([])
  const [activeMeetingId, setActiveMeetingId] = useState<string | null>(null)
  const [userCoordinates, setUserCoordinates] = useState<Coordinates | null>(null)
  const [legalTab, setLegalTab] = useState<LegalTab | null>(null)
  const [showNotifications, setShowNotifications] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const profileRef = useRef<MemberProfile>(EMPTY_MEMBER_PROFILE)
  const sessionRef = useRef<string | null>(null)
  profileRef.current = profile
  sessionRef.current = sessionEmail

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
          secureGet(SESSION_EMAIL_KEY),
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
        const token = await getAuthToken()
        if (savedEmail && token) {
          setSessionEmail(savedEmail)
          // Sessão persistida: sincroniza Perfil Base e Encontros com o backend.
          // Se o token expirou, o handler de 401 limpa a sessão.
          try {
            const [remoteProfile, remoteMeetings] = await Promise.all([
              fetchProfile(),
              fetchMeetings(),
            ])
            if (!mounted) return
            setProfile(remoteProfile)
            setMeetings(remoteMeetings)
            setActiveMeetingId(remoteMeetings[0]?.id ?? null)
          } catch {
            // Offline: mantém o cache local (AsyncStorage)
          }
        }
      } catch {
        // Segue com estado inicial limpo caso o storage falhe
      } finally {
        if (mounted) setReady(true)
      }
    }

    hydrate()

    return () => {
      mounted = false
    }
  }, [])

  const resetSessionState = useCallback(() => {
    setSessionEmail(null)
    setProfile(EMPTY_MEMBER_PROFILE)
    setRequestText('')
    setIntent(null)
    setRecommendedVenues([])
    setGroupInsight({})
    setZeroTurnVenues([])
    setMeetings([])
    setActiveMeetingId(null)
    secureDelete(SESSION_EMAIL_KEY)
    AsyncStorage.multiRemove([PROFILE_STORAGE_KEY, MEETINGS_STORAGE_KEY]).catch(() => {})
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(() => {
      resetSessionState()
      setToast('Sua sessão expirou. Entre novamente.')
    })
    return () => setUnauthorizedHandler(null)
  }, [resetSessionState])

  // Push token exige sessão autenticada (POST /api/devices/push-token).
  useEffect(() => {
    if (!sessionEmail) return
    registerForPushNotifications().then((token) => {
      if (token) registerPushToken(token)
    })
  }, [sessionEmail])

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

  /** Aplica a mudança localmente (otimista) e persiste no backend quando há sessão. */
  const syncProfile = useCallback(
    (next: MemberProfile) => {
      setProfile(next)
      if (!sessionRef.current) return
      updateProfileRequest(pickProfileUpdate(next))
        .then((saved) => setProfile(saved))
        .catch((error) => {
          notify(describeError(error, 'Não foi possível salvar o Perfil Base no servidor.'))
        })
    },
    [notify],
  )

  const updateProfile = useCallback(
    (next: MemberProfile) => {
      syncProfile(next)
    },
    [syncProfile],
  )

  const patchProfile = useCallback(
    (updates: Partial<MemberProfile>) => {
      syncProfile({ ...profileRef.current, ...updates })
    },
    [syncProfile],
  )

  const startSession = useCallback(async (email: string, remoteProfile: MemberProfile) => {
    setSessionEmail(email)
    setProfile(remoteProfile)
    try {
      await secureSet(SESSION_EMAIL_KEY, email)
    } catch {
      // Storage indisponível: a sessão vale só até fechar o app
    }
    try {
      const remoteMeetings = await fetchMeetings()
      setMeetings(remoteMeetings)
      setActiveMeetingId(remoteMeetings[0]?.id ?? null)
    } catch {
      setMeetings([])
    }
  }, [])

  const signIn = useCallback(
    async (email: string, password: string): Promise<AuthResult> => {
      setLoading(true)
      try {
        const auth = await loginRequest(email.trim(), password)
        await startSession(auth.email, auth.profile)
        return null
      } catch (error) {
        return describeError(error, 'Não foi possível entrar: verifique sua conexão com a internet.')
      } finally {
        setLoading(false)
      }
    },
    [startSession],
  )

  const signUp = useCallback(
    async (name: string, email: string, password: string, birthdate?: string): Promise<AuthResult> => {
      setLoading(true)
      try {
        const auth = await signupRequest({
          name: name.trim(),
          email: email.trim(),
          password,
          ...(birthdate?.trim() ? { birthdate: birthdate.trim() } : {}),
        })
        await startSession(auth.email, auth.profile)
        return null
      } catch (error) {
        return describeError(error, 'Não foi possível criar a conta: verifique sua conexão com a internet.')
      } finally {
        setLoading(false)
      }
    },
    [startSession],
  )

  const requestPasswordReset = useCallback(
    async (email: string): Promise<boolean> => {
      try {
        const res = await forgotPasswordRequest(email.trim())
        notify(res.message)
        return true
      } catch (error) {
        notify(describeError(error, 'Não foi possível solicitar a recuperação de senha.'))
        return false
      }
    },
    [notify],
  )

  const signOut = useCallback(async () => {
    await clearAuthToken()
    resetSessionState()
  }, [resetSessionState])

  const refreshMeetings = useCallback(async () => {
    if (!sessionRef.current) return
    try {
      const remoteMeetings = await fetchMeetings()
      setMeetings(remoteMeetings)
    } catch {
      // Mantém o cache local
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
      notify('Não foi possível interpretar o pedido: verifique sua conexão.')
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
        const { venues, ...insight } = await fetchRecommendationsV2(
          intent,
          offset,
          userCoordinates,
          profile.interests,
        )
        setRecommendedVenues(venues)
        setGroupInsight(insight)
        setVenuePageOffset(offset)
        return 'ok'
      } catch {
        setRecommendedVenues([])
        setGroupInsight({})
        notify('Não foi possível buscar recomendações: verifique sua conexão.')
        return 'error'
      } finally {
        setLoading(false)
      }
    },
    [intent, userCoordinates, profile.interests, notify],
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
          venue,
        )
        setMeetings((prev) => [created, ...prev])
        setActiveMeetingId(created.id)
        return created.status === 'confirmado' ? 'confirmed' : 'pairing'
      } catch (error) {
        if (error instanceof ApiError && error.status === 403) {
          notify(error.message)
          return 'suspended'
        }
        notify(describeError(error, 'Não foi possível entrar no Slot de Pareamento: verifique sua conexão.'))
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
      notify('Não foi possível confirmar o Check-in Final: verifique sua conexão.')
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
        const result = await submitFeedback(activeMeeting.id, {
          satisfaction,
          safety,
          attendedCount,
          incident,
          comment,
          meetAgain,
        })
        setMeetings((prev) => prev.map((m) => (m.id === result.meeting.id ? result.meeting : m)))
        setProfile((curr) => ({
          ...curr,
          commitmentPoints: result.commitmentPoints,
          accountStatus: result.accountStatus,
        }))
        notify('Avaliação enviada! Obrigado por contribuir com a comunidade.')
        return true
      } catch {
        notify('Não foi possível enviar a avaliação: verifique sua conexão.')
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
      const updated = await cancelEarly(activeMeeting.id)
      setMeetings((prev) => prev.map((m) => (m.id === updated.id ? updated : m)))
      notify('Desistência prévia registrada sem penalidade de compromisso.')
      return true
    } catch {
      notify('Não foi possível registrar a desistência prévia: verifique sua conexão.')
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
        groupInsight,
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
        requestPasswordReset,
        signOut,
        refreshMeetings,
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
