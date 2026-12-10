import { useEffect, useState } from 'react'
import { ForgotPassword, LegalModal, Login, Signup, Welcome } from './components/AuthScreens'
import { Confirm, Home, Recommendations } from './components/DiscoveryScreens'
import { Nav, type Screen } from './components/Icons'
import { Feedback, Meeting, Meetings, PairingSlot } from './components/MeetingScreens'
import { OnboardingStyle, Preferences } from './components/OnboardingScreens'
import { Profile } from './components/ProfileScreen'
import {
  EMPTY_MEMBER_PROFILE,
  type InterpretedIntent,
  type MemberProfile,
  type RecommendationsResult,
  type ScheduledMeeting,
  type VerifiedVenue,
} from './data/bubblesData'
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
  setUnauthorizedHandler,
  signupRequest,
  submitFeedback,
  updateProfileRequest,
  type AuthResponse,
} from './services/api'

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback
}

export default function App() {
  const [screen, setScreen] = useState<Screen>('welcome')
  const [profile, setProfile] = useState<MemberProfile>(EMPTY_MEMBER_PROFILE)
  const [requestText, setRequestText] = useState('')
  const [intent, setIntent] = useState<InterpretedIntent | null>(null)
  const [recommendedVenues, setRecommendedVenues] = useState<VerifiedVenue[]>([])
  const [groupInsight, setGroupInsight] = useState<Omit<RecommendationsResult, 'venues'>>({})
  const [zeroTurnVenues, setZeroTurnVenues] = useState<VerifiedVenue[]>([])
  const [venuePageOffset, setVenuePageOffset] = useState(0)
  const [meetings, setMeetings] = useState<ScheduledMeeting[]>([])
  const [activeMeetingId, setActiveMeetingId] = useState<string | null>(null)
  const [legalTab, setLegalTab] = useState<'terms' | 'privacy' | null>(null)
  const [showNotifications, setShowNotifications] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const notify = (msg: string) => setToast(msg)

  const resetSession = () => {
    setProfile(EMPTY_MEMBER_PROFILE)
    setMeetings([])
    setActiveMeetingId(null)
    setIntent(null)
    setRequestText('')
    setRecommendedVenues([])
  }

  // Sessão persistida: restaura Perfil Base e Encontros; 401 encerra a sessão.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      resetSession()
      setToast('Sua sessão expirou. Entre novamente.')
      setScreen('welcome')
    })
    if (getAuthToken()) {
      Promise.all([fetchProfile(), fetchMeetings()])
        .then(([remoteProfile, remoteMeetings]) => {
          setProfile(remoteProfile)
          setMeetings(remoteMeetings)
          setScreen('home')
        })
        .catch(() => {})
    }
    return () => setUnauthorizedHandler(null)
  }, [])

  const startSession = async (auth: AuthResponse) => {
    setProfile(auth.profile)
    try {
      setMeetings(await fetchMeetings())
    } catch {
      setMeetings([])
    }
  }

  /** Atualiza o Perfil Base localmente e persiste no backend quando autenticado. */
  const saveProfile = (next: MemberProfile) => {
    setProfile(next)
    if (!getAuthToken()) return
    updateProfileRequest(next)
      .then(setProfile)
      .catch((error) => notify(errorMessage(error, 'Não foi possível salvar o Perfil Base.')))
  }

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), 3200)
    return () => window.clearTimeout(timer)
  }, [toast])

  useEffect(() => {
    if (screen !== 'home') return
    let active = true
    fetchZeroTurnRecommendations(profile)
      .then((venues) => {
        if (active) setZeroTurnVenues(venues)
      })
      .catch(() => {
        if (active) setZeroTurnVenues([])
      })
    return () => {
      active = false
    }
  }, [screen, profile])

  const showNav = ['home', 'pairing-slot', 'meeting', 'meetings', 'profile'].includes(screen)
  const navigate = (next: Screen) => {
    setShowNotifications(false)
    setScreen(next)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const activeMeeting = meetings.find((m) => m.id === activeMeetingId) ?? meetings[0] ?? null
  const nextUpcomingMeeting =
    meetings.find((m) => m.status === 'confirmado' || m.status === 'em_formacao') ?? null

  const handleSubmitRequest = async () => {
    try {
      const parsed = await interpretIntent(requestText, profile)
      setIntent(parsed)
      setVenuePageOffset(0)
      navigate('confirm')
    } catch {
      notify('Não foi possível interpretar o pedido: verifique sua conexão.')
    }
  }

  const handleLoadRecommendations = async (offset = 0) => {
    if (!intent) return
    try {
      const { venues, ...insight } = await fetchRecommendationsV2(intent, offset, profile.interests)
      setRecommendedVenues(venues)
      setGroupInsight(insight)
      setVenuePageOffset(offset)
      navigate('recommendations')
    } catch {
      setRecommendedVenues([])
      setGroupInsight({})
      navigate('recommendations')
      notify('Não foi possível buscar recomendações: verifique sua conexão.')
    }
  }

  const handleEnterPairingSlot = async (venue: VerifiedVenue, activityLabel?: string) => {
    if (profile.accountStatus === 'suspenso_temporario') {
      notify('Sua conta está pausada por No-Show. Verifique seu status na aba Perfil.')
      navigate('profile')
      return
    }
    try {
      const created = await joinPairingSlot(
        venue.placeId,
        activityLabel || intent?.activity || venue.vibe,
        venue,
      )
      setMeetings((prev) => [created, ...prev])
      setActiveMeetingId(created.id)
      navigate(created.status === 'confirmado' ? 'meeting' : 'pairing-slot')
    } catch {
      notify('Não foi possível entrar no Slot de Pareamento: verifique sua conexão.')
    }
  }

  const handleToggleCheckin = async () => {
    if (!activeMeeting) return
    try {
      const updated = await confirmCheckin(activeMeeting.id)
      setMeetings((prev) => prev.map((m) => (m.id === updated.id ? updated : m)))
      notify('Check-in Final atualizado!')
    } catch {
      notify('Não foi possível confirmar o Check-in Final: verifique sua conexão.')
    }
  }

  const handleCompleteFeedback = async (
    satisfaction: number,
    safety: number,
    attendedCount: number,
    incident?: string,
  ) => {
    if (!activeMeeting) return
    try {
      const result = await submitFeedback(activeMeeting.id, { satisfaction, safety, attendedCount, incident })
      setMeetings((prev) => prev.map((m) => (m.id === result.meeting.id ? result.meeting : m)))
      setProfile((curr) => ({
        ...curr,
        commitmentPoints: result.commitmentPoints,
        accountStatus: result.accountStatus,
      }))
      notify('Avaliação enviada! Obrigado por contribuir com a comunidade.')
      navigate('meetings')
    } catch {
      notify('Não foi possível enviar a avaliação: verifique sua conexão.')
    }
  }

  const handleCancelEarly = async () => {
    if (!activeMeeting) return
    try {
      const updated = await cancelEarly(activeMeeting.id)
      setMeetings((prev) => prev.map((m) => (m.id === updated.id ? updated : m)))
      notify('Desistência prévia registrada sem penalidade de compromisso.')
      navigate('meetings')
    } catch {
      notify('Não foi possível registrar a desistência prévia: verifique sua conexão.')
    }
  }

  return (
    <div className={`app-shell ${profile.largeText ? 'large-text' : ''}`}>
      {toast && <div className="toast-banner" role="status">{toast}</div>}
      {legalTab && <LegalModal tab={legalTab} onClose={() => setLegalTab(null)} />}

      {screen === 'welcome' && (
        <Welcome
          start={() => navigate('home')}
          signup={() => navigate('signup')}
          login={() => navigate('login')}
        />
      )}

      {screen === 'login' && (
        <Login
          back={() => navigate('welcome')}
          goSignup={() => navigate('signup')}
          goForgot={() => navigate('forgot-password')}
          done={async (email, password) => {
            try {
              await startSession(await loginRequest(email, password))
              navigate('home')
            } catch (error) {
              notify(errorMessage(error, 'Não foi possível entrar: verifique sua conexão.'))
            }
          }}
        />
      )}

      {screen === 'forgot-password' && (
        <ForgotPassword
          back={() => navigate('login')}
          onSend={async (email) => {
            try {
              notify((await forgotPasswordRequest(email)).message)
              return true
            } catch (error) {
              notify(errorMessage(error, 'Não foi possível solicitar a recuperação de senha.'))
              return false
            }
          }}
        />
      )}

      {screen === 'signup' && (
        <Signup
          back={() => navigate('welcome')}
          goLogin={() => navigate('login')}
          done={async (form) => {
            try {
              await startSession(await signupRequest(form))
              navigate('preferences')
            } catch (error) {
              notify(errorMessage(error, 'Não foi possível criar a conta: verifique sua conexão.'))
            }
          }}
          onOpenLegal={(tab) => setLegalTab(tab)}
        />
      )}

      {screen === 'preferences' && (
        <Preferences
          initialSelected={profile.interests}
          back={() => navigate('signup')}
          done={(interests) => {
            saveProfile({ ...profile, interests })
            navigate('onboarding-style')
          }}
        />
      )}

      {screen === 'onboarding-style' && (
        <OnboardingStyle
          profile={profile}
          back={() => navigate('preferences')}
          done={(updates) => {
            saveProfile({ ...profile, ...updates })
            notify('Perfil Base salvo com seus filtros de conforto e acessibilidade.')
            navigate('home')
          }}
        />
      )}

      {screen === 'home' && (
        <Home
          profile={profile}
          request={requestText}
          onChangeRequest={setRequestText}
          zeroTurnVenues={zeroTurnVenues}
          activeMeeting={nextUpcomingMeeting}
          showNotifications={showNotifications}
          onToggleNotifications={() => setShowNotifications((o) => !o)}
          onNavigate={navigate}
          onProfile={() => navigate('profile')}
          onSubmit={handleSubmitRequest}
          onQuickChoose={(venue) => handleEnterPairingSlot(venue, venue.vibe)}
          onNotify={notify}
        />
      )}

      {screen === 'confirm' && (
        <Confirm
          intent={intent}
          onUpdateIntent={setIntent}
          back={() => navigate('home')}
          next={() => handleLoadRecommendations(0)}
        />
      )}

      {screen === 'recommendations' && (
        <Recommendations
          venues={recommendedVenues}
          message={groupInsight.message}
          highlightPlaceId={groupInsight.highlightPlaceId}
          highlightReason={groupInsight.highlightReason}
          back={() => navigate('confirm')}
          choose={(venue) => handleEnterPairingSlot(venue)}
          onMoreOptions={() => handleLoadRecommendations(venuePageOffset + 1)}
        />
      )}

      {screen === 'pairing-slot' && activeMeeting && (
        <PairingSlot
          profile={profile}
          meeting={activeMeeting}
          showNotifications={showNotifications}
          onToggleNotifications={() => setShowNotifications((o) => !o)}
          onNavigate={navigate}
          onProfile={() => navigate('profile')}
          onChooseOtherVenue={() => navigate('recommendations')}
          onCancelEarly={handleCancelEarly}
        />
      )}

      {screen === 'meeting' && activeMeeting && (
        <Meeting
          profile={profile}
          meeting={activeMeeting}
          showNotifications={showNotifications}
          onToggleNotifications={() => setShowNotifications((o) => !o)}
          onNavigate={navigate}
          onProfile={() => navigate('profile')}
          onToggleCheckin={handleToggleCheckin}
          onCancelEarly={handleCancelEarly}
          onRefresh={() => {
            fetchMeetings().then(setMeetings).catch(() => undefined)
          }}
          goMeetings={() => navigate('meetings')}
          feedback={() => navigate('feedback')}
          onNotify={notify}
        />
      )}

      {screen === 'meetings' && (
        <Meetings
          profile={profile}
          meetings={meetings}
          showNotifications={showNotifications}
          onToggleNotifications={() => setShowNotifications((o) => !o)}
          onNavigate={navigate}
          onProfile={() => navigate('profile')}
          openMeeting={(id, status) => {
            setActiveMeetingId(id)
            navigate(status === 'em_formacao' || status === 'cancelado_quorum' ? 'pairing-slot' : 'meeting')
          }}
          goHome={() => navigate('home')}
        />
      )}

      {screen === 'feedback' && activeMeeting && (
        <Feedback
          venueName={activeMeeting.venue.name}
          groupSize={activeMeeting.slotMembersCount}
          done={handleCompleteFeedback}
        />
      )}

      {screen === 'profile' && (
        <Profile
          profile={profile}
          activeMeeting={nextUpcomingMeeting}
          showNotifications={showNotifications}
          onToggleNotifications={() => setShowNotifications((o) => !o)}
          onNavigate={navigate}
          onUpdateProfile={saveProfile}
          onSignOut={() => {
            clearAuthToken()
            resetSession()
            navigate('welcome')
          }}
          onEditInterests={() => navigate('preferences')}
          onEditStyle={() => navigate('onboarding-style')}
          onOpenLegal={(tab) => setLegalTab(tab)}
        />
      )}

      {showNav && <Nav current={screen} go={navigate}/>}
    </div>
  )
}
