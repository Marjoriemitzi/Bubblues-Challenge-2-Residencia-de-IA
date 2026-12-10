import type { BottomTabScreenProps } from '@react-navigation/bottom-tabs'
import { useFocusEffect, type CompositeScreenProps } from '@react-navigation/native'
import type { NativeStackScreenProps } from '@react-navigation/native-stack'
import { useCallback, useEffect, useState } from 'react'
import {
  ActivityIndicator,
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
import { Icon, Stepper, type IconName } from '../components/Icons'
import { RegionPicker } from '../components/RegionPicker'
import {
  AppHeader,
  Chip,
  EvidenceModal,
  FlowHeader,
  PrimaryButton,
  SecondaryButton,
  TextButton,
} from '../components/Primitives'
import type { MainTabParamList, RootStackParamList } from '../navigation/types'
import { openExternalLink } from '../services/nativeFeatures'
import { formatElapsed, useVoiceRequest } from '../services/voiceInput'
import { useApp } from '../state/AppContext'
import { colors, radii, shadows, useTypography } from '../theme/tokens'
import {
  formatOpenSlotLabel,
  formatWheelchairLabel,
  type NoiseTolerance,
  type VerifiedVenue,
} from '../types/bubblesData'

type HomeProps = CompositeScreenProps<
  BottomTabScreenProps<MainTabParamList, 'Home'>,
  NativeStackScreenProps<RootStackParamList>
>

const EXAMPLES = [
  {
    label: 'Café tranquilo na Asa Sul',
    text: 'Quero um café tranquilo na Asa Sul no sábado à tarde para conversar sobre livros e tecnologia, com acesso para cadeirantes.',
    iconBg: colors.orange,
    iconColor: colors.pureWhite,
    icon: 'heart' as IconName,
  },
  {
    label: 'Caminhada leve no parque',
    text: 'Quero uma caminhada leve ao ar livre no Parque da Cidade pela manhã com pistas planas.',
    iconBg: colors.yellow,
    iconColor: colors.ink,
    icon: 'sun' as IconName,
  },
  {
    label: 'Visitar uma exposição',
    text: 'Quero visitar uma exposição cultural em local tranquilo na Asa Sul no domingo à tarde.',
    iconBg: colors.tangerine,
    iconColor: colors.ink,
    icon: 'star' as IconName,
  },
]

export function HomeScreen({ navigation }: HomeProps) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const {
    profile,
    requestText,
    setRequestText,
    zeroTurnVenues,
    userCoordinates,
    loading,
    refreshLocation,
    refreshZeroTurn,
    submitRequest,
    enterPairingSlot,
    notify,
  } = useApp()

  // Pedido falado → Whisper (servidor) → texto no campo; o áudio não é guardado (RNF02)
  const handleTranscribed = useCallback(
    (text: string) => {
      const current = requestText.trim()
      setRequestText((current ? `${current} ${text}` : text).slice(0, 500))
      notify('Pedido transcrito. Confira o texto e toque em "Encontrar meu grupo".')
    },
    [requestText, setRequestText, notify],
  )
  const voice = useVoiceRequest(handleTranscribed, notify)
  const micLabel =
    voice.status === 'recording'
      ? `Parar ${formatElapsed(voice.elapsedMs)}`
      : voice.status === 'transcribing'
        ? 'Ouvindo…'
        : 'Falar'

  useFocusEffect(
    useCallback(() => {
      refreshZeroTurn()
    }, [refreshZeroTurn]),
  )

  const firstName = profile.name.trim().split(/\s+/)[0] || 'visitante'

  const handleSubmit = async () => {
    const result = await submitRequest()
    if (result === 'ok') {
      navigation.navigate('Confirm')
    }
  }

  const handleQuickChoose = async (venue: VerifiedVenue) => {
    const outcome = await enterPairingSlot(venue, venue.vibe)
    if (outcome === 'suspended') {
      navigation.navigate('MainTabs', { screen: 'Profile' })
    } else if (outcome === 'confirmed') {
      navigation.navigate('Meeting')
    } else if (outcome === 'pairing') {
      navigation.navigate('PairingSlot')
    }
  }

  const handleRefreshGps = async () => {
    const coords = await refreshLocation()
    if (coords) {
      notify('Localização aproximada atualizada para filtrar locais próximos.')
    } else {
      notify('Permissão de localização indisponível; usando sua região padrão.')
    }
  }

  return (
    <KeyboardAvoidingView
      style={styles.screen}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <AppHeader onProfile={() => navigation.navigate('MainTabs', { screen: 'Profile' })} />
      <ScrollView
        contentContainerStyle={[
          styles.tabScrollBody,
          { paddingBottom: Math.max(insets.bottom + 110, 120) },
        ]}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.homeHero}>
          <View style={{ flex: 1 }}>
            <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>Olá, {firstName}</Text>
            <Text style={[styles.title, { fontSize: type.h1 }]}>
              O que você gostaria{'\n'}de fazer <Text style={styles.accent}>em boa companhia?</Text>
            </Text>
          </View>
          <View style={styles.miniIllustration}>
            <View style={styles.miniCircleMain} />
            <View style={styles.miniCircleOne} />
            <View style={styles.miniCircleTwo} />
            <Icon name="heart" size={26} color={colors.creamSoft} filled />
          </View>
        </View>

        <Pressable onPress={handleRefreshGps} style={styles.gpsPill}>
          <Icon name="location" size={16} color={colors.orange} />
          <Text style={[styles.gpsText, { fontSize: type.caption }]}>
            {userCoordinates
              ? `GPS ativo (${userCoordinates.latitude.toFixed(3)}, ${userCoordinates.longitude.toFixed(3)})`
              : `Região base: ${profile.region} · Toque para ativar GPS`}
          </Text>
        </Pressable>

        <View style={styles.requestCard}>
          <Text style={[styles.requestLabel, { fontSize: type.h3 }]}>Conte do seu jeito</Text>
          <View style={styles.inputWrap}>
            <TextInput
              multiline
              maxLength={500}
              value={requestText}
              onChangeText={setRequestText}
              placeholder="Ex: Quero um café tranquilo na Asa Sul no sábado à tarde para conversar sobre livros e tecnologia..."
              placeholderTextColor="#a38b80"
              style={[styles.textarea, { fontSize: type.body }]}
              textAlignVertical="top"
            />
            <Pressable
              testID="voice-button"
              accessibilityRole="button"
              accessibilityLabel={
                voice.status === 'recording' ? 'Parar gravação e transcrever' : 'Gravar pedido por voz'
              }
              accessibilityState={{ busy: voice.status === 'transcribing' }}
              disabled={voice.status === 'transcribing'}
              onPress={voice.toggle}
              style={({ pressed }) => [
                styles.micButton,
                voice.status === 'recording' && styles.micButtonRecording,
                pressed && { opacity: 0.85 },
              ]}
            >
              {voice.status === 'transcribing' ? (
                <ActivityIndicator size="small" color={colors.ink} />
              ) : (
                <Icon name="mic" size={24} color={voice.status === 'recording' ? colors.pureWhite : colors.ink} />
              )}
              <Text style={[styles.micText, voice.status === 'recording' && { color: colors.pureWhite }]}>
                {micLabel}
              </Text>
            </Pressable>
          </View>
          <View style={styles.requestBottom}>
            <Text style={[styles.mutedCaption, { fontSize: type.caption, flex: 1 }]}>
              Seu texto não fica armazenado após a interpretação (LGPD).
            </Text>
            <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
              {requestText.length}/500
            </Text>
          </View>
          <PrimaryButton
            label="Encontrar meu grupo"
            loading={loading}
            disabled={!requestText.trim()}
            onPress={handleSubmit}
            icon={<Icon name="sparkle" size={20} color={colors.pureWhite} />}
          />
        </View>

        <View style={styles.sectionBlock}>
          <Text style={[styles.sectionTitle, { fontSize: type.h3 }]}>Ou inspire-se por aqui</Text>
          <View style={styles.examplesWrap}>
            {EXAMPLES.map((example) => (
              <Pressable
                key={example.label}
                onPress={() => setRequestText(example.text)}
                style={({ pressed }) => [styles.exampleChip, pressed && { opacity: 0.82 }]}
              >
                <View style={[styles.exampleIcon, { backgroundColor: example.iconBg }]}>
                  <Icon name={example.icon} size={16} color={example.iconColor} />
                </View>
                <Text style={[styles.exampleText, { fontSize: type.small }]}>{example.label}</Text>
              </Pressable>
            ))}
          </View>
        </View>

        <View style={styles.sectionBlock}>
          <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>
            Sugestões rápidas (Zero-Turn)
          </Text>
          <Text style={[styles.sectionTitle, { fontSize: type.h2 }]}>
            Para ir direto ao encontro com seu Perfil Base
          </Text>
          <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
            3 categorias distintas · filtradas por acessibilidade e ruído
          </Text>

          {zeroTurnVenues.length > 0 ? (
            <View style={{ gap: 12, marginTop: 8 }}>
              {zeroTurnVenues.map((venue) => (
                <View key={venue.placeId} style={styles.zeroTurnCard}>
                  <View style={styles.venueBadge}>
                    <Text style={styles.venueBadgeText}>{venue.tag}</Text>
                  </View>
                  <Text style={[styles.venueCardName, { fontSize: type.h3 }]}>{venue.name}</Text>
                  <Text style={[styles.mutedSmall, { fontSize: type.small }]}>
                    {venue.kind} · {venue.time}
                  </Text>
                  <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                    {formatWheelchairLabel(venue.wheelchair)} · Ruído {venue.noiseLevel}
                  </Text>
                  <SecondaryButton
                    label="Entrar no grupo"
                    onPress={() => handleQuickChoose(venue)}
                    iconRight={<Icon name="arrow" size={18} color={colors.brown} />}
                    style={{ marginTop: 6 }}
                  />
                </View>
              ))}
            </View>
          ) : (
            <View style={styles.emptyNotice}>
              <Text style={[styles.mutedSmall, { fontSize: type.small }]}>
                Aguardando conexão com a API de recomendações para carregar locais verificados
                compatíveis com o seu Perfil Base.
              </Text>
            </View>
          )}
        </View>

        <View style={styles.safetyNote}>
          <Icon name="shield" size={20} color={colors.orange} />
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={[styles.boldBrown, { fontSize: type.label }]}>
              Você está em um espaço seguro
            </Text>
            <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
              Todos os encontros acontecem em locais públicos verificados no OpenStreetMap em
              Brasília.
            </Text>
          </View>
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  )
}

export function ConfirmScreen({
  navigation,
}: NativeStackScreenProps<RootStackParamList, 'Confirm'>) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const { intent, setIntent, loadRecommendations, loading } = useApp()
  const [editingField, setEditingField] = useState<'activity' | 'vibe' | 'when' | 'region' | null>(
    null,
  )

  const handleLoadRecommendations = async () => {
    const res = await loadRecommendations(0)
    if (res === 'ok' || res === 'error') {
      navigation.navigate('Recommendations')
    }
  }

  if (!intent) {
    return (
      <View style={styles.screen}>
        <FlowHeader onBack={() => navigation.goBack()} />
        <ScrollView contentContainerStyle={styles.flowContainer}>
          <Stepper step={1} />
          <View style={styles.emptyState}>
            <View style={styles.emptyCircle}>
              <Icon name="sparkle" size={30} color={colors.orange} />
            </View>
            <Text style={[styles.venueCardName, { fontSize: type.h2 }]}>
              Nenhuma intenção interpretada
            </Text>
            <Text style={[styles.mutedSmall, { fontSize: type.small, textAlign: 'center' }]}>
              Envie um pedido na tela inicial conectado à API de NLU para revisar os filtros
              extraídos.
            </Text>
            <PrimaryButton label="Voltar para o início" onPress={() => navigation.goBack()} />
          </View>
        </ScrollView>
      </View>
    )
  }

  if (intent.status !== 'VALID') {
    const isOutOfScope = intent.status === 'OUT_OF_SCOPE'
    return (
      <View style={styles.screen}>
        <FlowHeader onBack={() => navigation.goBack()} />
        <ScrollView
          contentContainerStyle={[
            styles.flowContainer,
            { paddingBottom: Math.max(insets.bottom + 24, 32) },
          ]}
        >
          <Stepper step={1} />
          <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>
            {isOutOfScope ? 'Fora do escopo social' : 'Sem local compatível no DF'}
          </Text>
          <Text style={[styles.title, { fontSize: type.h1 }]}>
            Não conseguimos{'\n'}
            <Text style={styles.accent}>seguir com este pedido</Text>
          </Text>
          <View style={styles.abstentionCard}>
            <View style={styles.abstentionHeader}>
              <View style={styles.roundOrange}>
                <Icon name="shield" size={20} color={colors.pureWhite} />
              </View>
              <Text style={[styles.venueCardName, { fontSize: type.h3, flex: 1 }]}>
                Abstenção segura ativada
              </Text>
            </View>
            <Text style={[styles.lead, { fontSize: type.small }]}>{intent.reason}</Text>
            <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
              Por segurança (RNF01), o Bubbles nunca inventa locais nem recomenda espaços sem
              verificação ativa na base oficial OpenStreetMap.
            </Text>
          </View>
          <PrimaryButton
            label="Ajustar meu pedido"
            onPress={() => navigation.goBack()}
            icon={<Icon name="arrow" size={20} color={colors.pureWhite} />}
          />
        </ScrollView>
      </View>
    )
  }

  const details: Array<{
    key: 'activity' | 'vibe' | 'when' | 'region'
    icon: IconName
    label: string
    value: string
  }> = [
    { key: 'activity', icon: 'heart', label: 'Atividade', value: intent.activity },
    {
      key: 'vibe',
      icon: 'sun',
      label: 'Clima & ruído',
      value: `${intent.vibe} (ruído ${intent.noiseTolerance})`,
    },
    { key: 'when', icon: 'calendar', label: 'Quando', value: intent.when },
    {
      key: 'region',
      icon: 'location',
      label: 'Região & acesso',
      value: `${intent.region}${intent.wheelchairRequired ? ' · Acessível (PCD)' : ''}`,
    },
  ]

  return (
    <KeyboardAvoidingView
      style={styles.screen}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <FlowHeader onBack={() => navigation.goBack()} />
      <ScrollView
        contentContainerStyle={[
          styles.flowContainer,
          { paddingBottom: Math.max(insets.bottom + 24, 32) },
        ]}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        <Stepper step={1} />
        <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>Entendemos assim</Text>
        <Text style={[styles.title, { fontSize: type.h1 }]}>
          É isso que você{'\n'}
          <Text style={styles.accent}>está procurando?</Text>
        </Text>
        <Text style={[styles.lead, { fontSize: type.small }]}>
          Confira os detalhes extraídos do seu pedido. Toque em qualquer cartão para ajustar.
        </Text>

        <View style={{ gap: 10 }}>
          {details.map((detail) => (
            <Pressable
              key={detail.key}
              onPress={() =>
                setEditingField((current) => (current === detail.key ? null : detail.key))
              }
              style={({ pressed }) => [styles.detailCard, pressed && { opacity: 0.88 }]}
            >
              <View style={styles.detailIcon}>
                <Icon name={detail.icon} size={20} color={colors.orange} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>{detail.label}</Text>
                <Text style={[styles.boldBrown, { fontSize: type.label }]}>{detail.value}</Text>
              </View>
              <Icon name="edit" size={18} color={colors.orange} />
            </Pressable>
          ))}
        </View>

        {editingField && (
          <View style={styles.editorCard}>
            {editingField === 'activity' && (
              <View style={{ gap: 8 }}>
                <Text style={[styles.boldBrown, { fontSize: type.small }]}>Atividade desejada</Text>
                <TextInput
                  style={[styles.singleInput, { fontSize: type.body }]}
                  value={intent.activity}
                  onChangeText={(text) => setIntent({ ...intent, activity: text })}
                />
              </View>
            )}

            {editingField === 'vibe' && (
              <View style={{ gap: 10 }}>
                <Text style={[styles.boldBrown, { fontSize: type.small }]}>
                  Tolerância sensorial (nível de ruído)
                </Text>
                <View style={styles.chipsWrap}>
                  {(
                    [
                      ['baixo', 'Baixo (silencioso)'],
                      ['moderado', 'Moderado (cafés e parques)'],
                      ['indiferente', 'Indiferente'],
                    ] as const
                  ).map(([val, label]) => (
                    <Chip
                      key={val}
                      label={label}
                      active={intent.noiseTolerance === val}
                      onPress={() =>
                        setIntent({ ...intent, noiseTolerance: val as NoiseTolerance })
                      }
                    />
                  ))}
                </View>
              </View>
            )}

            {editingField === 'when' && (
              <View style={{ gap: 10 }}>
                <Text style={[styles.boldBrown, { fontSize: type.small }]}>Turno preferido</Text>
                <View style={styles.chipsWrap}>
                  {Array.from(
                    new Set([
                      intent.when,
                      'Manhã (09h — 12h)',
                      'Sábado à tarde',
                      'Domingo pela manhã',
                      'Início da noite (18h — 21h)',
                    ]),
                  ).map((slot) => (
                    <Chip
                      key={slot}
                      label={slot}
                      active={intent.when === slot}
                      onPress={() => setIntent({ ...intent, when: slot })}
                    />
                  ))}
                </View>
              </View>
            )}

            {editingField === 'region' && (
              <View style={{ gap: 12 }}>
                <Text style={[styles.boldBrown, { fontSize: type.small }]}>
                  Região em Brasília (DF) · até {intent.maxRadiusKm} km
                </Text>
                <RegionPicker
                  value={intent.region.split('·')[0].trim()}
                  onChange={(reg) => setIntent({ ...intent, region: `${reg} · até ${intent.maxRadiusKm} km` })}
                />
                <View style={styles.toggleRow}>
                  <Switch
                    value={intent.wheelchairRequired}
                    onValueChange={(val) => setIntent({ ...intent, wheelchairRequired: val })}
                    trackColor={{ false: colors.line, true: colors.orange }}
                    thumbColor={colors.pureWhite}
                  />
                  <Text style={[styles.toggleLabel, { fontSize: type.small }]}>
                    Exigir acessibilidade física (acesso plano / cadeira de rodas)
                  </Text>
                </View>
              </View>
            )}

            <SecondaryButton
              label="Concluir ajuste"
              onPress={() => setEditingField(null)}
              style={{ marginTop: 6 }}
            />
          </View>
        )}

        <View style={styles.privacyInline}>
          <Icon name="sparkle" size={18} color={colors.orange} />
          <Text style={[styles.mutedSmall, { fontSize: type.caption, flex: 1 }]}>
            <Text style={styles.boldBrown}>A tecnologia só ajuda a entender seu pedido.</Text> Seu
            texto original já foi descartado e você sempre confirma antes de seguirmos.
          </Text>
        </View>

        <View style={{ gap: 10 }}>
          <PrimaryButton
            label="Está certinho"
            loading={loading}
            onPress={handleLoadRecommendations}
            icon={<Icon name="check" size={20} color={colors.pureWhite} />}
          />
          <SecondaryButton label="Reescrever pedido" onPress={() => navigation.goBack()} />
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  )
}

export function RecommendationsScreen({
  navigation,
}: NativeStackScreenProps<RootStackParamList, 'Recommendations'>) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const {
    recommendedVenues,
    groupInsight,
    venuePageOffset,
    loading,
    loadRecommendations,
    enterPairingSlot,
  } = useApp()

  const [selectedId, setSelectedId] = useState<string>(recommendedVenues[0]?.placeId ?? '')
  const [evidenceVenue, setEvidenceVenue] = useState<VerifiedVenue | null>(null)

  useEffect(() => {
    if (
      recommendedVenues.length > 0 &&
      !recommendedVenues.some((v) => v.placeId === selectedId)
    ) {
      setSelectedId(recommendedVenues[0].placeId)
    }
  }, [recommendedVenues, selectedId])

  const handleChoose = async (venue: VerifiedVenue) => {
    setSelectedId(venue.placeId)
    const outcome = await enterPairingSlot(venue)
    if (outcome === 'suspended') {
      navigation.navigate('MainTabs', { screen: 'Profile' })
    } else if (outcome === 'confirmed') {
      navigation.navigate('Meeting')
    } else if (outcome === 'pairing') {
      navigation.navigate('PairingSlot')
    }
  }

  return (
    <View style={styles.screen}>
      <EvidenceModal venue={evidenceVenue} onClose={() => setEvidenceVenue(null)} />
      <FlowHeader onBack={() => navigation.goBack()} />

      <ScrollView
        contentContainerStyle={[
          styles.flowContainer,
          { paddingBottom: Math.max(insets.bottom + 28, 36) },
        ]}
        showsVerticalScrollIndicator={false}
      >
        <Stepper step={2} />
        <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>
          Locais verificados em Brasília
        </Text>
        <Text style={[styles.title, { fontSize: type.h1 }]}>
          Escolha seu{'\n'}
          <Text style={styles.accent}>próximo encontro</Text>
        </Text>
        <Text style={[styles.lead, { fontSize: type.small }]}>
          3 opções verificadas no OpenStreetMap, perto de você e filtradas pelas suas necessidades
          de conforto e acessibilidade.
        </Text>

        {recommendedVenues.length > 0 && groupInsight.message ? (
          <View style={styles.agentMessage} testID="agent-message" accessibilityLabel="Resposta do assistente">
            <Icon name="sparkle" size={18} color={colors.orange} />
            <Text style={[styles.agentMessageText, { fontSize: type.caption }]}>
              {groupInsight.message}
            </Text>
          </View>
        ) : null}

        {recommendedVenues.length > 0 ? (
          <View style={{ gap: 16 }}>
            {recommendedVenues.map((venue) => {
              const isSelected = selectedId === venue.placeId
              const isHighlight = groupInsight.highlightPlaceId === venue.placeId
              const visualBg =
                venue.tone === 'orange'
                  ? colors.orange
                  : venue.tone === 'yellow'
                    ? colors.yellow
                    : colors.tangerine
              return (
                <Pressable
                  key={venue.placeId}
                  onPress={() => setSelectedId(venue.placeId)}
                  style={[
                    styles.venueCard,
                    isSelected && styles.venueCardSelected,
                    isHighlight && styles.venueCardHighlight,
                  ]}
                >
                  <View style={[styles.venueVisual, { backgroundColor: visualBg }]}>
                    <View style={styles.venueTag}>
                      <Text style={styles.venueTagText}>{venue.tag}</Text>
                    </View>
                    {isHighlight ? (
                      <View
                        style={styles.groupHighlightBadge}
                        testID="group-highlight"
                        accessibilityLabel={groupInsight.highlightReason ?? 'Mais chance de formar grupo'}
                      >
                        <Text style={styles.groupHighlightText}>Mais chance de formar grupo</Text>
                      </View>
                    ) : null}
                    <View style={styles.mapPin}>
                      <Icon name="location" size={22} color={colors.orange} />
                    </View>
                  </View>

                  <View style={styles.venueBody}>
                    <View style={styles.venueTitleRow}>
                      <View style={{ flex: 1 }}>
                        <Text style={[styles.venueCardName, { fontSize: type.h3 }]}>
                          {venue.name}
                        </Text>
                        <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                          {venue.kind}
                        </Text>
                      </View>
                      <View style={styles.ratingBadge}>
                        <Icon name="star" size={14} color={colors.yellow} filled />
                        <Text style={[styles.boldBrown, { fontSize: type.caption }]}>
                          {venue.rating}
                        </Text>
                      </View>
                    </View>

                    <View style={{ gap: 6 }}>
                      <View style={styles.factRow}>
                        <Icon name="calendar" size={16} color={colors.orange} />
                        <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                          {venue.time}
                        </Text>
                      </View>
                      <View style={styles.factRow}>
                        <Icon name="route" size={16} color={colors.orange} />
                        <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                          {venue.distanceLabel}
                        </Text>
                      </View>
                      <View style={styles.factRow}>
                        <Icon name="people" size={16} color={colors.orange} />
                        <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
                          {venue.groupSize} pessoas (3 a 8)
                        </Text>
                      </View>
                      {formatOpenSlotLabel(venue.openSlotMembers) ? (
                        <View style={styles.factRow} testID="open-slot">
                          <Icon name="people" size={16} color={colors.orange} />
                          <Text style={[styles.openSlotText, { fontSize: type.caption }]}>
                            {formatOpenSlotLabel(venue.openSlotMembers)}
                          </Text>
                        </View>
                      ) : null}
                    </View>

                    <View style={styles.chipsWrap}>
                      <View style={styles.venueBadge}>
                        <Text style={styles.venueBadgeText}>
                          {formatWheelchairLabel(venue.wheelchair)}
                        </Text>
                      </View>
                      <View style={styles.venueBadge}>
                        <Text style={styles.venueBadgeText}>Ruído {venue.noiseLevel}</Text>
                      </View>
                    </View>

                    <View style={styles.verifiedBanner}>
                      <Icon name="shield" size={16} color={colors.orange} />
                      <Text style={[styles.mutedCaption, { fontSize: type.caption, flex: 1 }]}>
                        <Text style={styles.boldBrown}>Local público verificado</Text> · aberto até{' '}
                        {venue.openUntil} ·{' '}
                        <Text
                          style={styles.osmInlineLink}
                          onPress={() => openExternalLink(venue.osmUrl)}
                        >
                          {venue.osmLabel}
                        </Text>
                      </Text>
                    </View>

                    <View style={styles.factRow}>
                      <Icon name="sparkle" size={16} color={colors.yellow} />
                      <Text style={[styles.mutedSmall, { fontSize: type.caption, flex: 1 }]}>
                        {venue.matchReason}
                      </Text>
                    </View>

                    {isSelected ? (
                      <PrimaryButton
                        label="Entrar no Slot de Pareamento"
                        loading={loading}
                        onPress={() => handleChoose(venue)}
                        icon={<Icon name="arrow" size={18} color={colors.pureWhite} />}
                      />
                    ) : (
                      <SecondaryButton
                        label="Entrar no Slot de Pareamento"
                        onPress={() => handleChoose(venue)}
                        iconRight={<Icon name="arrow" size={18} color={colors.brown} />}
                      />
                    )}

                    <View style={{ alignItems: 'center', paddingTop: 4 }}>
                      <TextButton
                        label={`Ver transparência do score (${Math.round(venue.scoreDecomposition.total * 100)}%)`}
                        fontSize={type.caption}
                        onPress={() => setEvidenceVenue(venue)}
                      />
                    </View>
                  </View>
                </Pressable>
              )
            })}

            <View style={{ alignItems: 'center', marginTop: 4 }}>
              <TextButton
                label="Ver outras opções verificadas no DF"
                onPress={() => loadRecommendations(venuePageOffset + 1)}
              />
            </View>
          </View>
        ) : (
          <View style={styles.emptyState}>
            <View style={styles.emptyCircle}>
              <Icon name="location" size={30} color={colors.orange} />
            </View>
            <Text style={[styles.venueCardName, { fontSize: type.h2 }]}>
              Nenhum local retornado pela API
            </Text>
            <Text style={[styles.mutedSmall, { fontSize: type.small, textAlign: 'center' }]}>
              Conecte o motor de busca híbrida (PostGIS + pgvector) ou ajuste os filtros do pedido.
            </Text>
            <PrimaryButton label="Voltar e ajustar" onPress={() => navigation.goBack()} />
          </View>
        )}
      </ScrollView>
    </View>
  )
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: colors.creamSoft,
  },
  tabScrollBody: {
    paddingHorizontal: 18,
    paddingTop: 20,
    gap: 18,
  },
  homeHero: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 12,
  },
  eyebrow: {
    color: colors.orange,
    fontWeight: '800',
    letterSpacing: 1.5,
    textTransform: 'uppercase',
    marginBottom: 4,
  },
  title: {
    color: colors.ink,
    fontWeight: '800',
    letterSpacing: -0.7,
    lineHeight: 36,
  },
  accent: {
    color: colors.orange,
  },
  lead: {
    color: colors.muted,
    lineHeight: 22,
  },
  miniIllustration: {
    width: 78,
    height: 78,
    alignItems: 'center',
    justifyContent: 'center',
    position: 'relative',
  },
  miniCircleMain: {
    position: 'absolute',
    inset: 6,
    borderRadius: 36,
    backgroundColor: colors.orange,
  },
  miniCircleOne: {
    position: 'absolute',
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: colors.yellow,
    top: -4,
    right: 0,
  },
  miniCircleTwo: {
    position: 'absolute',
    width: 14,
    height: 14,
    borderRadius: 7,
    backgroundColor: colors.tangerine,
    bottom: 2,
    right: 2,
  },
  gpsPill: {
    alignSelf: 'flex-start',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radii.pill,
    paddingHorizontal: 12,
    paddingVertical: 7,
  },
  gpsText: {
    color: colors.brown,
    fontWeight: '700',
  },
  requestCard: {
    backgroundColor: colors.white,
    borderRadius: radii.xxl,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 18,
    gap: 12,
    ...shadows.card,
  },
  requestLabel: {
    color: colors.ink,
    fontWeight: '800',
  },
  inputWrap: {
    flexDirection: 'row',
    gap: 10,
    backgroundColor: colors.creamSoft,
    borderWidth: 2,
    borderColor: colors.lineInput,
    borderRadius: radii.lg,
    padding: 12,
  },
  textarea: {
    flex: 1,
    minHeight: 104,
    color: colors.ink,
    lineHeight: 22,
  },
  micButton: {
    width: 72,
    borderRadius: 15,
    backgroundColor: colors.tangerine,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 4,
    paddingVertical: 10,
  },
  micButtonRecording: {
    backgroundColor: colors.orange,
  },
  micText: {
    fontSize: 12,
    fontWeight: '800',
    color: colors.ink,
  },
  requestBottom: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: 10,
  },
  mutedCaption: {
    color: colors.muted,
    lineHeight: 18,
  },
  openSlotText: {
    color: colors.ink,
    fontWeight: '700',
    lineHeight: 18,
  },
  mutedSmall: {
    color: colors.muted,
    lineHeight: 20,
  },
  sectionBlock: {
    gap: 8,
  },
  sectionTitle: {
    color: colors.ink,
    fontWeight: '800',
  },
  examplesWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  exampleChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.white,
    borderRadius: radii.pill,
    paddingVertical: 7,
    paddingLeft: 7,
    paddingRight: 14,
  },
  exampleIcon: {
    width: 30,
    height: 30,
    borderRadius: 15,
    alignItems: 'center',
    justifyContent: 'center',
  },
  exampleText: {
    color: colors.brown,
    fontWeight: '700',
  },
  zeroTurnCard: {
    backgroundColor: colors.white,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 16,
    gap: 6,
    ...shadows.card,
  },
  venueBadge: {
    alignSelf: 'flex-start',
    backgroundColor: colors.creamWarm,
    borderRadius: radii.pill,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  venueBadgeText: {
    color: colors.brown,
    fontSize: 11,
    fontWeight: '800',
  },
  venueCardName: {
    color: colors.brown,
    fontWeight: '800',
  },
  emptyNotice: {
    backgroundColor: colors.white,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 16,
    marginTop: 6,
  },
  safetyNote: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 12,
    backgroundColor: colors.creamTint,
    borderRadius: radii.lg,
    padding: 16,
  },
  boldBrown: {
    color: colors.brown,
    fontWeight: '800',
  },
  flowContainer: {
    paddingHorizontal: 18,
    paddingTop: 22,
    gap: 14,
  },
  emptyState: {
    alignItems: 'center',
    paddingVertical: 42,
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
  abstentionCard: {
    backgroundColor: colors.white,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 18,
    gap: 12,
  },
  abstentionHeader: {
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
  detailCard: {
    backgroundColor: colors.pureWhite,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 14,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  detailIcon: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: colors.cream,
    alignItems: 'center',
    justifyContent: 'center',
  },
  editorCard: {
    backgroundColor: colors.white,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.orange,
    padding: 16,
    gap: 10,
  },
  singleInput: {
    height: 48,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.creamSoft,
    paddingHorizontal: 12,
    color: colors.ink,
  },
  chipsWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  toggleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  toggleLabel: {
    flex: 1,
    color: colors.ink,
    fontWeight: '600',
  },
  privacyInline: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 10,
    backgroundColor: colors.creamGold,
    borderRadius: radii.lg,
    padding: 14,
  },
  venueCard: {
    borderRadius: radii.xl,
    borderWidth: 2,
    borderColor: 'transparent',
    backgroundColor: colors.pureWhite,
    overflow: 'hidden',
    ...shadows.card,
  },
  venueCardSelected: {
    borderColor: colors.orange,
  },
  venueVisual: {
    height: 126,
    position: 'relative',
    justifyContent: 'center',
    alignItems: 'center',
  },
  venueTag: {
    position: 'absolute',
    top: 12,
    left: 12,
    backgroundColor: 'rgba(255, 253, 249, 0.94)',
    borderRadius: radii.pill,
    paddingHorizontal: 12,
    paddingVertical: 5,
  },
  venueTagText: {
    color: colors.brown,
    fontSize: 11,
    fontWeight: '800',
  },
  agentMessage: {
    flexDirection: 'row',
    gap: 10,
    alignItems: 'flex-start',
    backgroundColor: '#fff5df',
    borderRadius: 16,
    padding: 14,
    marginBottom: 16,
  },
  agentMessageText: {
    flex: 1,
    color: colors.ink,
    lineHeight: 19,
  },
  venueCardHighlight: {
    borderWidth: 2,
    borderColor: colors.orange,
  },
  groupHighlightBadge: {
    position: 'absolute',
    top: 12,
    right: 12,
    backgroundColor: colors.orange,
    borderRadius: radii.pill,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  groupHighlightText: {
    color: colors.pureWhite,
    fontSize: 11,
    fontWeight: '800',
  },
  mapPin: {
    width: 46,
    height: 46,
    borderRadius: 23,
    backgroundColor: colors.pureWhite,
    alignItems: 'center',
    justifyContent: 'center',
    ...shadows.card,
  },
  venueBody: {
    padding: 16,
    gap: 10,
  },
  venueTitleRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    gap: 10,
  },
  ratingBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: radii.pill,
    backgroundColor: colors.creamSoft,
  },
  factRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
  },
  verifiedBanner: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
    backgroundColor: colors.creamWarm,
    borderRadius: radii.sm,
    padding: 10,
  },
  osmInlineLink: {
    color: colors.orange,
    fontWeight: '800',
    textDecorationLine: 'underline',
  },
})
