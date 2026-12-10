import type { BottomTabScreenProps } from '@react-navigation/bottom-tabs'
import type { CompositeScreenProps } from '@react-navigation/native'
import type { NativeStackScreenProps } from '@react-navigation/native-stack'
import { useEffect, useState, type ReactNode } from 'react'
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { Icon, Logo, Stepper } from '../components/Icons'
import {
  AppHeader,
  Chip,
  FlowHeader,
  PrimaryButton,
  SecondaryButton,
  TextButton,
} from '../components/Primitives'
import type { MainTabParamList, RootStackParamList } from '../navigation/types'
import {
  openExternalLink,
  scheduleLocalCheckinReminder,
  shareMeetingItinerary,
} from '../services/nativeFeatures'
import { useApp } from '../state/AppContext'
import { colors, radii, shadows, useTypography } from '../theme/tokens'
import { formatWheelchairLabel, icebreakerState, type ScheduledMeeting } from '../types/bubblesData'

type MeetingsTabProps = CompositeScreenProps<
  BottomTabScreenProps<MainTabParamList, 'Meetings'>,
  NativeStackScreenProps<RootStackParamList>
>

function TicketCard({
  meeting,
  footer,
}: {
  meeting: ScheduledMeeting
  footer: ReactNode
}) {
  const type = useTypography()
  const { venue } = meeting
  return (
    <View style={styles.ticket}>
      <View style={styles.ticketGlow} />
      <View style={styles.ticketHeaderRow}>
        <View style={styles.ticketDateBox}>
          <Text style={styles.ticketDay}>{venue.dateDay}</Text>
          <View>
            <Text style={styles.ticketMonth}>{venue.dateMonth}</Text>
            <Text style={styles.ticketMonth}>{venue.dateWeekday}</Text>
          </View>
        </View>
        <View style={styles.ticketMain}>
          <Text style={[styles.eyebrowYellow, { fontSize: type.eyebrow }]}>
            {meeting.activity}
          </Text>
          <Text style={[styles.ticketTitle, { fontSize: type.h2 }]}>{venue.name}</Text>
          <View style={styles.ticketMetaRow}>
            <Icon name="clock" size={16} color={colors.ticketSub} />
            <Text style={[styles.ticketMetaText, { fontSize: type.caption }]}>
              {venue.hoursRange}
            </Text>
          </View>
          <View style={styles.ticketMetaRow}>
            <Icon name="location" size={16} color={colors.ticketSub} />
            <Text style={[styles.ticketMetaText, { fontSize: type.caption, flex: 1 }]}>
              {venue.address}
            </Text>
          </View>
        </View>
      </View>
      <View style={styles.ticketDivider} />
      {footer}
    </View>
  )
}

export function PairingSlotScreen({
  navigation,
}: NativeStackScreenProps<RootStackParamList, 'PairingSlot'>) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const { activeMeeting, cancelMeetingEarly, loading } = useApp()

  if (!activeMeeting) {
    return (
      <View style={styles.screen}>
        <FlowHeader onBack={() => navigation.goBack()} />
        <View style={styles.emptyState}>
          <Text style={[styles.boldBrown, { fontSize: type.h2 }]}>
            Nenhum Slot de Pareamento selecionado
          </Text>
          <PrimaryButton
            label="Voltar aos encontros"
            onPress={() => navigation.navigate('MainTabs', { screen: 'Meetings' })}
          />
        </View>
      </View>
    )
  }

  const isCancelledQuorum = activeMeeting.status === 'cancelado_quorum'

  const handleCancelEarly = async () => {
    const ok = await cancelMeetingEarly()
    if (ok) {
      navigation.navigate('MainTabs', { screen: 'Meetings' })
    }
  }

  return (
    <View style={styles.screen}>
      <AppHeader onProfile={() => navigation.navigate('MainTabs', { screen: 'Profile' })} />
      <ScrollView
        contentContainerStyle={[
          styles.flowBody,
          { paddingBottom: Math.max(insets.bottom + 28, 36) },
        ]}
        showsVerticalScrollIndicator={false}
      >
        <Stepper step={3} />

        {isCancelledQuorum ? (
          <>
            <View style={styles.successHeading}>
              <View style={[styles.successIcon, { backgroundColor: colors.brown }]}>
                <Icon name="shield" size={30} color={colors.pureWhite} />
              </View>
              <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>
                Proteção de Quórum Mínimo
              </Text>
              <Text style={[styles.titleCenter, { fontSize: type.h1 }]}>
                Encontro reagendado{'\n'}
                <Text style={styles.accent}>preventivamente</Text>
              </Text>
              <Text style={[styles.leadCenter, { fontSize: type.small }]}>
                O Check-in Final fechou com menos de 3 Membros confirmados (
                {activeMeeting.confirmedCheckinCount}/3).
              </Text>
            </View>

            <View style={styles.infoCard}>
              <View style={styles.cardHeaderRow}>
                <View style={styles.roundOrange}>
                  <Icon name="people" size={20} color={colors.pureWhite} />
                </View>
                <Text style={[styles.boldBrown, { fontSize: type.h3, flex: 1 }]}>
                  Nunca deixamos virar encontro 1-a-1
                </Text>
              </View>
              <Text style={[styles.mutedSmall, { fontSize: type.small }]}>
                Para sua segurança e conforto emocional, o Bubbles exige o piso absoluto de 3
                confirmados. Nenhuma penalidade foi aplicada a você.
              </Text>
              <PrimaryButton
                label="Escolher outro Local Verificado"
                onPress={() => navigation.navigate('Recommendations')}
                icon={<Icon name="arrow" size={18} color={colors.pureWhite} />}
              />
            </View>
          </>
        ) : (
          <>
            <View style={styles.successHeading}>
              <View style={styles.successIcon}>
                <Icon name="people" size={30} color={colors.pureWhite} />
              </View>
              <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>
                Slot de Pareamento em formação
              </Text>
              <Text style={[styles.titleCenter, { fontSize: type.h1 }]}>
                Quase lá!{'\n'}
                <Text style={styles.accent}>Reunindo seu grupo</Text>
              </Text>
              <Text style={[styles.leadCenter, { fontSize: type.small }]}>
                Assim que 3 a 8 Membros com afinidades compatíveis aderirem a este Local Verificado
                e turno, o Encontro é confirmado.
              </Text>
            </View>

            <TicketCard
              meeting={activeMeeting}
              footer={
                <View style={{ gap: 6 }}>
                  <Text style={[styles.ticketStrong, { fontSize: type.label }]}>
                    {activeMeeting.slotMembersCount} de 3 mínimos (até 8)
                  </Text>
                  <Text style={[styles.ticketMetaText, { fontSize: type.caption }]}>
                    Afinidades:{' '}
                    {activeMeeting.groupInterests.slice(0, 3).join(' · ') || 'Compatíveis'}
                  </Text>
                  <View style={styles.progressTrack}>
                    <View
                      style={[
                        styles.progressFill,
                        {
                          width: `${Math.min(
                            100,
                            Math.round((activeMeeting.slotMembersCount / 3) * 100),
                          )}%`,
                        },
                      ]}
                    />
                  </View>
                </View>
              }
            />

            <View style={styles.bannerCard}>
              <Text style={[styles.boldBrown, { fontSize: type.label }]}>
                Mediação passiva sem chat prévio
              </Text>
              <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                Não abrimos chat antes do encontro para evitar fadiga de decisão. A Pauta Quebra-Gelo
                será liberada 30 min antes, após o Check-in Final.
              </Text>
            </View>

            <View style={styles.centerLinks}>
              <TextButton
                label={loading ? 'Processando...' : 'Desistência prévia (sem penalidade)'}
                color={colors.orange}
                onPress={handleCancelEarly}
              />
            </View>
          </>
        )}
      </ScrollView>
    </View>
  )
}

export function MeetingScreen({
  navigation,
}: NativeStackScreenProps<RootStackParamList, 'Meeting'>) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const { activeMeeting, toggleCheckin, cancelMeetingEarly, loading, notify, refreshMeetings } = useApp()
  const [showSafetyGuide, setShowSafetyGuide] = useState(false)
  const pauta = activeMeeting ? icebreakerState(activeMeeting) : null
  const releaseMs = pauta?.releaseAt?.getTime() ?? null

  // A pauta do grupo abre 30 min antes do encontro: recarrega quando chega a hora, se a tela estiver aberta.
  useEffect(() => {
    if (!pauta || pauta.released || releaseMs === null) return
    const espera = releaseMs - Date.now() + 1500
    if (espera > 6 * 60 * 60 * 1000) return
    const timer = setTimeout(() => {
      refreshMeetings().catch(() => undefined)
    }, Math.max(espera, 0))
    return () => clearTimeout(timer)
  }, [pauta?.released, releaseMs, refreshMeetings])

  if (!activeMeeting) {
    return (
      <View style={styles.screen}>
        <FlowHeader onBack={() => navigation.goBack()} />
        <View style={styles.emptyState}>
          <Text style={[styles.boldBrown, { fontSize: type.h2 }]}>
            Nenhum encontro selecionado
          </Text>
          <PrimaryButton
            label="Ver meus encontros"
            onPress={() => navigation.navigate('MainTabs', { screen: 'Meetings' })}
          />
        </View>
      </View>
    )
  }

  const { venue } = activeMeeting

  const handleReminder = async () => {
    const ok = await scheduleLocalCheckinReminder(activeMeeting)
    if (ok) {
      notify('Lembrete local do Check-in Final agendado no dispositivo.')
    } else {
      notify('Ative as notificações nas configurações para receber lembretes.')
    }
  }

  const handleShare = async () => {
    const result = await shareMeetingItinerary(activeMeeting)
    if (result === 'copied') {
      notify('Itinerário copiado para compartilhar com alguém de confiança.')
    } else if (result === 'failed') {
      notify('Não foi possível compartilhar o itinerário neste dispositivo.')
    }
  }

  const handleCancelEarly = async () => {
    const ok = await cancelMeetingEarly()
    if (ok) {
      navigation.navigate('MainTabs', { screen: 'Meetings' })
    }
  }

  return (
    <View style={styles.screen}>
      <AppHeader onProfile={() => navigation.navigate('MainTabs', { screen: 'Profile' })} />
      <ScrollView
        contentContainerStyle={[
          styles.flowBody,
          { paddingBottom: Math.max(insets.bottom + 28, 36) },
        ]}
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.successHeading}>
          <View style={styles.successIcon}>
            <Icon name="check" size={30} color={colors.pureWhite} />
          </View>
          <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>Tudo combinado</Text>
          <Text style={[styles.titleCenter, { fontSize: type.h1 }]}>
            Seu encontro{'\n'}
            <Text style={styles.accent}>está confirmado!</Text>
          </Text>
          <Text style={[styles.leadCenter, { fontSize: type.small }]}>
            Agora é só chegar. A gente cuida dos lembretes e da Pauta Quebra-Gelo.
          </Text>
        </View>

        <TicketCard
          meeting={activeMeeting}
          footer={
            <View style={{ gap: 4 }}>
              <Text style={[styles.ticketStrong, { fontSize: type.label }]}>
                Seu grupo tem {activeMeeting.slotMembersCount} pessoas
              </Text>
              <Text style={[styles.ticketMetaText, { fontSize: type.caption }]}>
                {activeMeeting.groupInterests.slice(0, 3).join(' · ') || 'Afinidades em comum'}
              </Text>
            </View>
          }
        />

        <View style={styles.bannerCard}>
          <Text style={[styles.boldBrown, { fontSize: type.label }]}>
            {activeMeeting.checkedIn
              ? 'Check-in Final confirmado!'
              : 'Check-in Final (30 a 60 min antes)'}
          </Text>
          <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
            O encontro ocorre com quórum mínimo de 3 confirmados (nunca vira encontro 1-a-1).
            Desistência prévia antes da janela não gera penalidade.
          </Text>
          {activeMeeting.checkedIn ? (
            <SecondaryButton
              label="Presença confirmada"
              onPress={toggleCheckin}
              style={{ marginTop: 4 }}
            />
          ) : (
            <PrimaryButton
              label="Confirmar Check-in Final"
              loading={loading}
              onPress={toggleCheckin}
              style={{ marginTop: 4 }}
            />
          )}
        </View>

        <View style={styles.infoCard}>
          <View style={styles.cardHeaderRow}>
            <View style={styles.roundYellow}>
              <Icon name="sparkle" size={20} color={colors.brown} />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={[styles.boldBrown, { fontSize: type.label }]}>
                Pauta Quebra-Gelo (liberada 30 min antes)
              </Text>
              <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                3 tópicos leves baseados nas afinidades em comum, sem expor dados individuais:
              </Text>
            </View>
          </View>
          {pauta?.released ? (
            <View style={{ gap: 8 }} testID="icebreakers">
              {pauta.topics.map((topic) => (
                <View key={topic} style={styles.icebreakerItem}>
                  <Text style={[styles.inkText, { fontSize: type.small }]}>• {topic}</Text>
                </View>
              ))}
            </View>
          ) : (
            <View style={[styles.icebreakerItem, styles.icebreakerLocked]} testID="icebreakers-locked">
              <Icon name="clock" size={16} color={colors.orange} />
              <Text style={[styles.mutedCaption, { fontSize: type.caption, flex: 1 }]}>
                {pauta?.releaseLabel
                  ? `Liberada às ${pauta.releaseLabel}, 30 minutos antes do encontro, com os gostos em comum do grupo.`
                  : 'Liberada 30 minutos antes do encontro, com os gostos em comum do grupo.'}
              </Text>
            </View>
          )}
        </View>

        <View style={{ gap: 10 }}>
          <PrimaryButton
            label="Lembrar do encontro"
            onPress={handleReminder}
            icon={<Icon name="calendar" size={18} color={colors.pureWhite} />}
          />
          <SecondaryButton
            label="Como chegar (OSM)"
            onPress={() => openExternalLink(venue.osmUrl)}
            iconLeft={<Icon name="route" size={18} color={colors.brown} />}
          />
        </View>

        <View style={styles.infoCard}>
          <View style={styles.cardHeaderRow}>
            <View style={styles.roundOrange}>
              <Icon name="shield" size={20} color={colors.pureWhite} />
            </View>
            <View style={{ flex: 1, gap: 4 }}>
              <Text style={[styles.boldBrown, { fontSize: type.label }]}>Encontro seguro</Text>
              <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                Local público verificado ({venue.osmLabel}),{' '}
                {formatWheelchairLabel(venue.wheelchair).toLowerCase()} e ruído {venue.noiseLevel}.
              </Text>
              <TextButton
                label={showSafetyGuide ? 'Ocultar orientações' : 'Ver orientações'}
                color={colors.orange}
                fontSize={type.caption}
                onPress={() => setShowSafetyGuide((open) => !open)}
              />
            </View>
          </View>

          {showSafetyGuide && (
            <View style={styles.safetyDrawer}>
              <Text style={[styles.mutedSmall, { fontSize: type.caption }]}>
                1. Encontre o grupo sempre dentro do espaço público verificado ({venue.name}).
              </Text>
              <Text style={[styles.mutedSmall, { fontSize: type.caption }]}>
                2. Se precisar cancelar antes do Check-in Final, use a Desistência Prévia sem
                nenhuma penalidade.
              </Text>
              <Text style={[styles.mutedSmall, { fontSize: type.caption }]}>
                3. Ao final, avalie sua satisfação e sensação de segurança para melhorar as próximas
                recomendações.
              </Text>
            </View>
          )}
        </View>

        <View style={styles.infoCard}>
          <View style={styles.cardHeaderRow}>
            <View style={styles.roundYellow}>
              <Icon name="people" size={20} color={colors.brown} />
            </View>
            <View style={{ flex: 1, gap: 4 }}>
              <Text style={[styles.boldBrown, { fontSize: type.label }]}>Compartilhe o plano</Text>
              <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                Envie os detalhes do encontro para alguém da sua confiança.
              </Text>
              <TextButton
                label="Compartilhar itinerário"
                color={colors.orange}
                fontSize={type.caption}
                onPress={handleShare}
              />
            </View>
          </View>
        </View>

        <View style={styles.centerLinks}>
          <TextButton
            label="Ver meus encontros"
            color={colors.orange}
            onPress={() => navigation.navigate('MainTabs', { screen: 'Meetings' })}
          />
          <TextButton
            label="Avaliar encontro"
            color={colors.orange}
            onPress={() => navigation.navigate('Feedback')}
          />
          {activeMeeting.status === 'confirmado' && (
            <TextButton
              label="Desistência prévia (sem penalidade)"
              color={colors.orange}
              onPress={handleCancelEarly}
            />
          )}
        </View>
      </ScrollView>
    </View>
  )
}

export function MeetingsScreen({ navigation }: MeetingsTabProps) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const { meetings, selectMeeting } = useApp()
  const [tab, setTab] = useState<'Próximos' | 'Anteriores' | 'Cancelados'>('Próximos')

  const filtered = meetings.filter((m) => {
    if (tab === 'Próximos') return m.status === 'confirmado' || m.status === 'em_formacao'
    if (tab === 'Anteriores') return m.status === 'concluido'
    return m.status === 'cancelado' || m.status === 'cancelado_quorum'
  })

  const openMeeting = (id: string, status: ScheduledMeeting['status']) => {
    selectMeeting(id)
    if (status === 'em_formacao' || status === 'cancelado_quorum') {
      navigation.navigate('PairingSlot')
    } else {
      navigation.navigate('Meeting')
    }
  }

  return (
    <View style={styles.screen}>
      <AppHeader onProfile={() => navigation.navigate('MainTabs', { screen: 'Profile' })} />
      <ScrollView
        contentContainerStyle={[
          styles.flowBody,
          { paddingBottom: Math.max(insets.bottom + 110, 120) },
        ]}
        showsVerticalScrollIndicator={false}
      >
        <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>Sua agenda</Text>
        <Text style={[styles.titleLeft, { fontSize: type.h1 }]}>
          Meus <Text style={styles.accent}>encontros</Text>
        </Text>

        <View style={styles.tabRow}>
          {(['Próximos', 'Anteriores', 'Cancelados'] as const).map((item) => (
            <Pressable
              key={item}
              onPress={() => setTab(item)}
              style={[styles.tabButton, tab === item && styles.tabButtonActive]}
            >
              <Text
                style={[
                  styles.tabText,
                  { fontSize: type.small },
                  tab === item && styles.tabTextActive,
                ]}
              >
                {item}
              </Text>
            </Pressable>
          ))}
        </View>

        {filtered.length > 0 ? (
          <View style={{ gap: 14 }}>
            {filtered.map((item) => {
              const statusLabel =
                item.status === 'em_formacao'
                  ? `Slot em formação (${item.slotMembersCount}/3)`
                  : item.status === 'confirmado'
                    ? item.checkedIn
                      ? 'Check-in confirmado'
                      : 'Confirmado'
                    : item.status === 'concluido'
                      ? `Avaliado (${item.satisfaction ?? 5}/5)`
                      : item.status === 'cancelado_quorum'
                        ? 'Reagendado (quórum < 3)'
                        : 'Desistência prévia'
              return (
                <Pressable
                  key={item.id}
                  onPress={() => openMeeting(item.id, item.status)}
                  style={({ pressed }) => [styles.upcomingCard, pressed && { opacity: 0.9 }]}
                >
                  <View style={styles.cardDate}>
                    <Text style={styles.cardDateDay}>{item.venue.dateDay}</Text>
                    <Text style={styles.cardDateMonth}>{item.venue.dateMonth}</Text>
                  </View>
                  <View style={{ flex: 1, gap: 4 }}>
                    <View style={styles.statusPill}>
                      <Text style={styles.statusPillText}>{statusLabel}</Text>
                    </View>
                    <Text style={[styles.boldBrown, { fontSize: type.h3 }]}>{item.activity}</Text>
                    <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                      {item.venue.name} · {item.venue.time}
                    </Text>
                  </View>
                  <Icon name="chevron" size={20} color={colors.brown} />
                </Pressable>
              )
            })}

            <View style={styles.reminderCard}>
              <Icon name="clock" size={20} color={colors.orange} />
              <View style={{ flex: 1, gap: 3 }}>
                <Text style={[styles.boldBrown, { fontSize: type.label }]}>
                  Lembraremos você
                </Text>
                <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                  Avisos 24h e 2h antes, além do Check-in Final 30 a 60 min antes com quórum mínimo
                  de 3 confirmados e Pauta Quebra-Gelo.
                </Text>
              </View>
            </View>
          </View>
        ) : (
          <View style={styles.emptyState}>
            <View style={styles.emptyCircle}>
              <Icon name="calendar" size={30} color={colors.orange} />
            </View>
            <Text style={[styles.boldBrown, { fontSize: type.h2 }]}>Nada por aqui ainda</Text>
            <Text style={[styles.mutedSmall, { fontSize: type.small, textAlign: 'center' }]}>
              Quando houver encontros nesta categoria, eles vão aparecer aqui.
            </Text>
            <PrimaryButton
              label="Criar novo pedido"
              onPress={() => navigation.navigate('MainTabs', { screen: 'Home' })}
            />
          </View>
        )}
      </ScrollView>
    </View>
  )
}

export function FeedbackScreen({
  navigation,
}: NativeStackScreenProps<RootStackParamList, 'Feedback'>) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const { activeMeeting, completeFeedback, loading } = useApp()

  const [satisfaction, setSatisfaction] = useState(0)
  const [safety, setSafety] = useState(0)
  const [attendedCount, setAttendedCount] = useState(activeMeeting?.slotMembersCount ?? 3)
  const [incident, setIncident] = useState('nenhum')
  const [comment, setComment] = useState('')
  const [meetAgain, setMeetAgain] = useState(false)

  if (!activeMeeting) {
    return (
      <View style={styles.screen}>
        <FlowHeader onBack={() => navigation.goBack()} />
        <View style={styles.emptyState}>
          <Text style={[styles.boldBrown, { fontSize: type.h2 }]}>
            Nenhum encontro para avaliar
          </Text>
          <PrimaryButton label="Voltar" onPress={() => navigation.goBack()} />
        </View>
      </View>
    )
  }

  const handleSubmit = async () => {
    const ok = await completeFeedback(
      satisfaction,
      safety,
      attendedCount,
      incident === 'nenhum' ? undefined : incident,
      comment.trim() || undefined,
      meetAgain,
    )
    if (ok) {
      navigation.navigate('MainTabs', { screen: 'Meetings' })
    }
  }

  const attendanceOptions = Array.from(
    { length: Math.max(3, activeMeeting.slotMembersCount) },
    (_, i) => i + 1,
  )

  return (
    <KeyboardAvoidingView
      style={styles.screen}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <ScrollView
        contentContainerStyle={[
          styles.flowBody,
          {
            paddingTop: Math.max(insets.top + 18, 28),
            paddingBottom: Math.max(insets.bottom + 28, 36),
          },
        ]}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        <Logo />
        <View style={{ marginTop: 12, gap: 6 }}>
          <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>Queremos te ouvir</Text>
          <Text style={[styles.titleLeft, { fontSize: type.h1 }]}>
            Como foi o{'\n'}
            <Text style={styles.accent}>seu encontro?</Text>
          </Text>
          <Text style={[styles.mutedSmall, { fontSize: type.small }]}>
            Avalie sua experiência em {activeMeeting.venue.name}. Sua nota atualiza a reputação
            comunitária do local.
          </Text>
        </View>

        <View style={styles.infoCard}>
          <View style={styles.cardHeaderRow}>
            <View style={styles.roundOrange}>
              <Icon name="heart" size={20} color={colors.pureWhite} />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                Sobre a experiência
              </Text>
              <Text style={[styles.boldBrown, { fontSize: type.h3 }]}>Quanto você gostou?</Text>
            </View>
          </View>
          <View style={styles.starsRow}>
            {[1, 2, 3, 4, 5].map((star) => {
              const active = satisfaction >= star
              return (
                <Pressable
                  key={star}
                  onPress={() => setSatisfaction(star)}
                  style={styles.starButton}
                >
                  <Icon
                    name="star"
                    size={28}
                    color={active ? colors.yellow : colors.starEmpty}
                    filled={active}
                  />
                  <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>{star}</Text>
                </Pressable>
              )
            })}
          </View>
        </View>

        <View style={styles.infoCard}>
          <View style={styles.cardHeaderRow}>
            <View style={styles.roundYellow}>
              <Icon name="shield" size={20} color={colors.brown} />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>Sobre o cuidado</Text>
              <Text style={[styles.boldBrown, { fontSize: type.h3 }]}>
                Você se sentiu em segurança?
              </Text>
            </View>
          </View>
          <View style={styles.starsRow}>
            {[1, 2, 3, 4, 5].map((star) => {
              const active = safety >= star
              return (
                <Pressable key={star} onPress={() => setSafety(star)} style={styles.starButton}>
                  <Icon
                    name="star"
                    size={28}
                    color={active ? colors.yellow : colors.starEmpty}
                    filled={active}
                  />
                  <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>{star}</Text>
                </Pressable>
              )
            })}
          </View>
        </View>

        <View style={styles.infoCard}>
          <View style={styles.cardHeaderRow}>
            <View style={styles.roundOrange}>
              <Icon name="people" size={20} color={colors.pureWhite} />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                Presença efetiva (combate ao No-Show)
              </Text>
              <Text style={[styles.boldBrown, { fontSize: type.h3 }]}>
                Quantas pessoas compareceram?
              </Text>
            </View>
          </View>
          <View style={styles.chipsWrap}>
            {attendanceOptions.map((n) => (
              <Chip
                key={n}
                label={`${n} ${n === 1 ? 'pessoa' : 'pessoas'}`}
                active={attendedCount === n}
                onPress={() => setAttendedCount(n)}
              />
            ))}
          </View>

          <Text style={[styles.boldBrown, { fontSize: type.small, marginTop: 6 }]}>
            Houve algum problema no local ou com o grupo?
          </Text>
          <View style={styles.chipsWrap}>
            {(
              [
                ['nenhum', 'Tudo certo, local seguro e aberto'],
                ['fechado', 'Fechado ou sem acessibilidade'],
                ['barulho', 'Mais barulhento que o esperado'],
                ['conduta', 'Reportar conduta inadequada'],
              ] as const
            ).map(([val, label]) => (
              <Chip
                key={val}
                label={label}
                active={incident === val}
                onPress={() => setIncident(val)}
              />
            ))}
          </View>
        </View>

        <View style={{ gap: 8 }}>
          <Text style={[styles.boldBrown, { fontSize: type.label }]}>
            Quer contar mais? <Text style={styles.mutedCaption}>(Opcional)</Text>
          </Text>
          <TextInput
            multiline
            value={comment}
            onChangeText={setComment}
            placeholder="Escreva do seu jeito..."
            placeholderTextColor={colors.placeholder}
            style={[styles.commentInput, { fontSize: type.body }]}
            textAlignVertical="top"
          />
        </View>

        <View style={styles.meetAgainCard}>
          <Switch
            value={meetAgain}
            onValueChange={setMeetAgain}
            trackColor={{ false: colors.line, true: colors.orange }}
            thumbColor={colors.pureWhite}
          />
          <View style={{ flex: 1 }}>
            <Text style={[styles.boldBrown, { fontSize: type.label }]}>
              Quero encontrar esse grupo de novo
            </Text>
            <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
              Vamos considerar isso nos próximos encontros.
            </Text>
          </View>
        </View>

        <PrimaryButton
          label="Enviar avaliação"
          loading={loading}
          disabled={!satisfaction || !safety}
          onPress={handleSubmit}
          icon={<Icon name="arrow" size={18} color={colors.pureWhite} />}
        />
      </ScrollView>
    </KeyboardAvoidingView>
  )
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: colors.creamSoft,
  },
  flowBody: {
    paddingHorizontal: 18,
    paddingTop: 20,
    gap: 16,
  },
  successHeading: {
    alignItems: 'center',
    gap: 8,
    marginBottom: 4,
  },
  successIcon: {
    width: 62,
    height: 62,
    borderRadius: 31,
    backgroundColor: colors.orange,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 4,
  },
  eyebrow: {
    color: colors.orange,
    fontWeight: '800',
    letterSpacing: 1.5,
    textTransform: 'uppercase',
  },
  eyebrowYellow: {
    color: colors.yellow,
    fontWeight: '800',
    letterSpacing: 1.4,
    textTransform: 'uppercase',
  },
  titleCenter: {
    color: colors.ink,
    fontWeight: '800',
    letterSpacing: -0.7,
    textAlign: 'center',
    lineHeight: 36,
  },
  titleLeft: {
    color: colors.ink,
    fontWeight: '800',
    letterSpacing: -0.7,
    lineHeight: 36,
  },
  accent: {
    color: colors.orange,
  },
  leadCenter: {
    color: colors.muted,
    textAlign: 'center',
    lineHeight: 21,
  },
  ticket: {
    borderRadius: radii.xxl,
    backgroundColor: colors.brown,
    padding: 20,
    gap: 14,
    overflow: 'hidden',
    position: 'relative',
  },
  ticketGlow: {
    position: 'absolute',
    width: 140,
    height: 140,
    borderRadius: 70,
    backgroundColor: colors.orange,
    right: -60,
    top: -70,
  },
  ticketHeaderRow: {
    flexDirection: 'row',
    gap: 14,
    alignItems: 'center',
  },
  ticketDateBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingRight: 14,
    borderRightWidth: 1,
    borderRightColor: 'rgba(255,255,255,0.28)',
  },
  ticketDay: {
    fontSize: 40,
    fontWeight: '800',
    color: colors.yellow,
    lineHeight: 44,
  },
  ticketMonth: {
    color: colors.pureWhite,
    fontSize: 11,
    fontWeight: '800',
  },
  ticketMain: {
    flex: 1,
    gap: 4,
  },
  ticketTitle: {
    color: colors.pureWhite,
    fontWeight: '800',
  },
  ticketMetaRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 6,
  },
  ticketMetaText: {
    color: colors.ticketSub,
    lineHeight: 18,
  },
  ticketDivider: {
    height: 1,
    backgroundColor: 'rgba(255,255,255,0.2)',
  },
  ticketStrong: {
    color: colors.pureWhite,
    fontWeight: '800',
  },
  progressTrack: {
    height: 7,
    borderRadius: 6,
    backgroundColor: 'rgba(255,255,255,0.18)',
    overflow: 'hidden',
    marginTop: 4,
  },
  progressFill: {
    height: '100%',
    backgroundColor: colors.yellow,
    borderRadius: 6,
  },
  bannerCard: {
    backgroundColor: colors.creamGold,
    borderRadius: radii.xl,
    padding: 16,
    gap: 8,
  },
  infoCard: {
    backgroundColor: colors.white,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 16,
    gap: 12,
    ...shadows.card,
  },
  cardHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  roundOrange: {
    width: 42,
    height: 42,
    borderRadius: 14,
    backgroundColor: colors.orange,
    alignItems: 'center',
    justifyContent: 'center',
  },
  roundYellow: {
    width: 42,
    height: 42,
    borderRadius: 14,
    backgroundColor: colors.yellow,
    alignItems: 'center',
    justifyContent: 'center',
  },
  icebreakerItem: {
    backgroundColor: colors.creamSoft,
    borderRadius: radii.sm,
    padding: 10,
  },
  icebreakerLocked: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  inkText: {
    color: colors.ink,
    lineHeight: 20,
  },
  safetyDrawer: {
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: colors.line,
    gap: 6,
  },
  centerLinks: {
    alignItems: 'center',
    gap: 14,
    marginTop: 6,
  },
  boldBrown: {
    color: colors.brown,
    fontWeight: '800',
  },
  mutedCaption: {
    color: colors.muted,
    lineHeight: 18,
  },
  mutedSmall: {
    color: colors.muted,
    lineHeight: 20,
  },
  tabRow: {
    flexDirection: 'row',
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
  },
  tabButton: {
    flex: 1,
    paddingVertical: 12,
    alignItems: 'center',
    borderBottomWidth: 3,
    borderBottomColor: 'transparent',
  },
  tabButtonActive: {
    borderBottomColor: colors.orange,
  },
  tabText: {
    color: colors.muted,
    fontWeight: '800',
  },
  tabTextActive: {
    color: colors.orange,
  },
  upcomingCard: {
    backgroundColor: colors.pureWhite,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 14,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    ...shadows.card,
  },
  cardDate: {
    width: 72,
    height: 82,
    borderRadius: 16,
    backgroundColor: colors.orange,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cardDateDay: {
    fontSize: 28,
    fontWeight: '800',
    color: colors.pureWhite,
    lineHeight: 32,
  },
  cardDateMonth: {
    fontSize: 11,
    fontWeight: '800',
    color: colors.pureWhite,
  },
  statusPill: {
    alignSelf: 'flex-start',
    borderRadius: radii.pill,
    backgroundColor: '#fff3d7',
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  statusPillText: {
    color: colors.ink,
    fontSize: 11,
    fontWeight: '800',
  },
  reminderCard: {
    borderRadius: radii.xl,
    padding: 16,
    backgroundColor: colors.cream,
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 10,
  },
  emptyState: {
    alignItems: 'center',
    paddingVertical: 44,
    paddingHorizontal: 16,
    gap: 12,
  },
  emptyCircle: {
    width: 68,
    height: 68,
    borderRadius: 34,
    backgroundColor: colors.cream,
    alignItems: 'center',
    justifyContent: 'center',
  },
  starsRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: 8,
  },
  starButton: {
    flex: 1,
    backgroundColor: colors.creamSoft,
    borderRadius: 14,
    paddingVertical: 10,
    alignItems: 'center',
    gap: 4,
  },
  chipsWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  commentInput: {
    minHeight: 92,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.pureWhite,
    padding: 12,
    color: colors.ink,
  },
  meetAgainCard: {
    backgroundColor: colors.creamBanner,
    borderRadius: 16,
    padding: 14,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
})
