import type { NativeStackScreenProps } from '@react-navigation/native-stack'
import { useState } from 'react'
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  View,
} from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { Icon, Stepper, type IconName } from '../components/Icons'
import { Chip, FlowHeader, PrimaryButton, TextButton } from '../components/Primitives'
import type { RootStackParamList } from '../navigation/types'
import { useApp } from '../state/AppContext'
import { colors, radii, shadows, useTypography } from '../theme/tokens'
import type {
  ConversationStyle,
  MeetingFrequency,
  NoiseTolerance,
  Sociability,
} from '../types/bubblesData'

interface InterestOption {
  name: string
  icon: IconName
  tone: 'orange' | 'yellow' | 'cream' | 'brown'
}

const INTEREST_OPTIONS: InterestOption[] = [
  { name: 'Cafés & conversas', icon: 'heart', tone: 'orange' },
  { name: 'Ao ar livre', icon: 'sun', tone: 'yellow' },
  { name: 'Arte & cultura', icon: 'star', tone: 'brown' },
  { name: 'Gastronomia', icon: 'sparkle', tone: 'cream' },
  { name: 'Música ao vivo', icon: 'heart', tone: 'brown' },
  { name: 'Livros & leitura', icon: 'profile', tone: 'orange' },
  { name: 'Jogos de tabuleiro', icon: 'people', tone: 'yellow' },
  { name: 'Cinema & séries', icon: 'star', tone: 'brown' },
  { name: 'Viagens', icon: 'route', tone: 'cream' },
  { name: 'Tecnologia', icon: 'sparkle', tone: 'orange' },
  { name: 'Bem-estar', icon: 'sun', tone: 'yellow' },
  { name: 'Pets', icon: 'heart', tone: 'cream' },
]

function getToneColors(tone: InterestOption['tone']) {
  switch (tone) {
    case 'orange':
      return { bg: colors.orange, fg: colors.pureWhite }
    case 'yellow':
      return { bg: colors.yellow, fg: colors.ink }
    case 'cream':
      return { bg: colors.cream, fg: colors.ink }
    case 'brown':
      return { bg: colors.brown, fg: colors.creamSoft }
  }
}

export function PreferencesScreen({
  navigation,
  route,
}: NativeStackScreenProps<RootStackParamList, 'Preferences'>) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const { profile, patchProfile } = useApp()
  const mode = route.params?.mode ?? 'onboarding'
  const [selected, setSelected] = useState<string[]>(profile.interests)

  const toggle = (interest: string) => {
    setSelected((current) =>
      current.includes(interest)
        ? current.filter((item) => item !== interest)
        : [...current, interest],
    )
  }

  const handleFinish = (nextInterests: string[]) => {
    patchProfile({ interests: nextInterests })
    if (mode === 'edit') {
      navigation.goBack()
    } else {
      navigation.navigate('OnboardingStyle', { mode: 'onboarding' })
    }
  }

  return (
    <View style={styles.screen}>
      <FlowHeader
        onBack={() => navigation.goBack()}
        right={
          <TextButton
            label="Pular"
            color={colors.muted}
            onPress={() => handleFinish(selected.length ? selected : profile.interests)}
          />
        }
      />

      <ScrollView
        contentContainerStyle={{
          paddingHorizontal: 18,
          paddingTop: 20,
          paddingBottom: 150 + insets.bottom,
        }}
        showsVerticalScrollIndicator={false}
      >
        <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>
          Etapa 1 de 2 · Seus interesses
        </Text>
        <Text style={[styles.title, { fontSize: type.hero }]}>
          O que faz você{'\n'}
          <Text style={styles.accent}>perder a hora?</Text>
        </Text>
        <Text style={[styles.lead, { fontSize: type.small, marginTop: 10 }]}>
          Escolha pelo menos 3 interesses. É só tocar no que combina com você — dá para mudar tudo
          depois.
        </Text>

        <View style={styles.statusRow}>
          <View style={styles.countBadge}>
            <Text style={styles.countText}>{selected.length}</Text>
          </View>
          <View style={{ flex: 1 }}>
            <Text style={[styles.statusStrong, { fontSize: type.label }]}>
              {selected.length === 1 ? 'escolha feita' : 'escolhas feitas'}
            </Text>
            <Text style={[styles.mutedSmall, { fontSize: type.caption }]}>
              {selected.length < 3
                ? `Faltam ${3 - selected.length} para continuar`
                : 'Ótimo! Vamos ajustar seu estilo de convivência.'}
            </Text>
          </View>
        </View>

        <View style={styles.grid}>
          {INTEREST_OPTIONS.map((interest) => {
            const isSelected = selected.includes(interest.name)
            const palette = getToneColors(interest.tone)
            return (
              <Pressable
                key={interest.name}
                accessibilityRole="checkbox"
                accessibilityState={{ checked: isSelected }}
                onPress={() => toggle(interest.name)}
                style={({ pressed }) => [
                  styles.interestCard,
                  { backgroundColor: palette.bg },
                  isSelected && styles.interestCardSelected,
                  pressed && { opacity: 0.9 },
                ]}
              >
                <View
                  style={[
                    styles.interestCheck,
                    isSelected && { backgroundColor: colors.orange },
                  ]}
                >
                  <Icon
                    name={isSelected ? 'check' : interest.icon}
                    size={18}
                    color={isSelected ? colors.pureWhite : colors.brown}
                  />
                </View>
                <Text
                  style={[
                    styles.interestLabel,
                    { color: palette.fg, fontSize: type.body },
                  ]}
                >
                  {interest.name}
                </Text>
              </Pressable>
            )
          })}
        </View>
      </ScrollView>

      <View style={[styles.stickyFooter, { paddingBottom: Math.max(insets.bottom + 10, 16) }]}>
        <View style={styles.previewRow}>
          <View style={styles.miniBubbles}>
            <View style={[styles.miniBubble, { width: 32, height: 32, left: 0, bottom: 0, backgroundColor: colors.orange }]} />
            <View style={[styles.miniBubble, { width: 20, height: 20, right: 0, top: 0, backgroundColor: colors.yellow }]} />
            <View style={[styles.miniBubble, { width: 11, height: 11, right: 2, bottom: 0, backgroundColor: colors.tangerine }]} />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={[styles.statusStrong, { fontSize: type.label }]}>
              Sua bolha está ganhando forma
            </Text>
            <Text numberOfLines={1} style={[styles.mutedSmall, { fontSize: type.caption }]}>
              {selected.length
                ? selected.slice(0, 3).join(' · ')
                : 'Escolha o que você curte para começar'}
            </Text>
          </View>
        </View>
        <PrimaryButton
          label={`Continuar com ${selected.length} ${selected.length === 1 ? 'interesse' : 'interesses'}`}
          disabled={selected.length < 3}
          onPress={() => handleFinish(selected)}
          icon={<Icon name="arrow" size={20} color={colors.pureWhite} />}
        />
      </View>
    </View>
  )
}

export function OnboardingStyleScreen({
  navigation,
  route,
}: NativeStackScreenProps<RootStackParamList, 'OnboardingStyle'>) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const { profile, patchProfile, notify } = useApp()
  const mode = route.params?.mode ?? 'onboarding'

  const [sociability, setSociability] = useState<Sociability>(profile.sociability)
  const [conversationStyle, setConversationStyle] = useState<ConversationStyle>(
    profile.conversationStyle,
  )
  const [frequency, setFrequency] = useState<MeetingFrequency>(profile.frequency)
  const [noiseTolerance, setNoiseTolerance] = useState<NoiseTolerance>(profile.noiseTolerance)
  const [wheelchairRequired, setWheelchairRequired] = useState<boolean>(profile.wheelchairRequired)
  const [region, setRegion] = useState<string>(profile.region)

  const handleSave = () => {
    patchProfile({
      sociability,
      conversationStyle,
      frequency,
      noiseTolerance,
      wheelchairRequired,
      region,
    })
    notify('Perfil Base salvo com seus filtros de conforto e acessibilidade.')
    if (mode === 'edit') {
      navigation.goBack()
    } else {
      navigation.reset({
        index: 0,
        routes: [{ name: 'MainTabs', params: { screen: 'Home' } }],
      })
    }
  }

  return (
    <View style={styles.screen}>
      <FlowHeader onBack={() => navigation.goBack()} />
      <ScrollView
        contentContainerStyle={{
          paddingHorizontal: 18,
          paddingTop: 22,
          paddingBottom: Math.max(insets.bottom + 28, 36),
          gap: 18,
        }}
        showsVerticalScrollIndicator={false}
      >
        <Stepper step={2} total={2} />
        <View style={{ gap: 8 }}>
          <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>
            Perfil Base e conforto
          </Text>
          <Text style={[styles.title, { fontSize: type.h1 }]}>
            Como você prefere{'\n'}
            <Text style={styles.accent}>os encontros?</Text>
          </Text>
          <Text style={[styles.lead, { fontSize: type.small }]}>
            Essas escolhas evitam locais barulhentos ou sem acessibilidade desde a primeira
            recomendação.
          </Text>
        </View>

        <View style={styles.questionBlock}>
          <Text style={[styles.questionTitle, { fontSize: type.label }]}>
            1. Como você se considera?
          </Text>
          <View style={styles.chipsWrap}>
            {(
              [
                ['introvertido', 'Introvertido(a)'],
                ['ambivertido', 'Ambivertido(a)'],
                ['extrovertido', 'Extrovertido(a)'],
              ] as const
            ).map(([val, label]) => (
              <Chip
                key={val}
                label={label}
                active={sociability === val}
                onPress={() => setSociability(val)}
              />
            ))}
          </View>
        </View>

        <View style={styles.questionBlock}>
          <Text style={[styles.questionTitle, { fontSize: type.label }]}>
            2. Tolerância sensorial (nível de ruído do local)
          </Text>
          <View style={styles.chipsWrap}>
            {(
              [
                ['baixo', 'Lugares tranquilos (baixo ruído)'],
                ['moderado', 'Moderado (cafés e parques)'],
                ['indiferente', 'Tanto faz'],
              ] as const
            ).map(([val, label]) => (
              <Chip
                key={val}
                label={label}
                active={noiseTolerance === val}
                onPress={() => setNoiseTolerance(val)}
              />
            ))}
          </View>
        </View>

        <View style={styles.questionBlock}>
          <Text style={[styles.questionTitle, { fontSize: type.label }]}>
            3. Como prefere conversar?
          </Text>
          <View style={styles.chipsWrap}>
            {(
              [
                ['profundas', 'Conversas profundas'],
                ['leves', 'Conversas leves e descontraídas'],
                ['tanto_faz', 'Tanto faz'],
              ] as const
            ).map(([val, label]) => (
              <Chip
                key={val}
                label={label}
                active={conversationStyle === val}
                onPress={() => setConversationStyle(val)}
              />
            ))}
          </View>
        </View>

        <View style={styles.questionBlock}>
          <Text style={[styles.questionTitle, { fontSize: type.label }]}>
            4. Com que frequência gostaria de sair?
          </Text>
          <View style={styles.chipsWrap}>
            {(
              [
                ['semanal', 'Toda semana'],
                ['mensal', 'Algumas vezes no mês'],
                ['ocasional', 'Ocasionalmente'],
              ] as const
            ).map(([val, label]) => (
              <Chip
                key={val}
                label={label}
                active={frequency === val}
                onPress={() => setFrequency(val)}
              />
            ))}
          </View>
        </View>

        <View style={styles.questionBlock}>
          <Text style={[styles.questionTitle, { fontSize: type.label }]}>
            5. Região em Brasília e acessibilidade física
          </Text>
          <View style={styles.chipsWrap}>
            {['Asa Sul', 'Asa Norte', 'Plano Piloto'].map((reg) => (
              <Chip
                key={reg}
                label={reg}
                active={region === reg}
                onPress={() => setRegion(reg)}
              />
            ))}
          </View>
          <View style={styles.toggleRow}>
            <Switch
              value={wheelchairRequired}
              onValueChange={setWheelchairRequired}
              trackColor={{ false: colors.line, true: colors.orange }}
              thumbColor={colors.pureWhite}
            />
            <Text style={[styles.toggleText, { fontSize: type.small }]}>
              Exigir sempre locais com acesso plano / cadeira de rodas (Hard Filter)
            </Text>
          </View>
        </View>

        <PrimaryButton
          label="Salvar Perfil Base e começar"
          onPress={handleSave}
          icon={<Icon name="check" size={20} color={colors.pureWhite} />}
        />
      </ScrollView>
    </View>
  )
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: colors.creamSoft,
  },
  eyebrow: {
    color: colors.orange,
    fontWeight: '800',
    letterSpacing: 1.5,
    textTransform: 'uppercase',
  },
  title: {
    color: colors.ink,
    fontWeight: '800',
    letterSpacing: -0.7,
    lineHeight: 38,
    marginTop: 4,
  },
  accent: {
    color: colors.orange,
  },
  lead: {
    color: colors.muted,
    lineHeight: 22,
  },
  statusRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    marginTop: 18,
    marginBottom: 18,
  },
  countBadge: {
    width: 48,
    height: 48,
    borderRadius: 16,
    backgroundColor: colors.orange,
    alignItems: 'center',
    justifyContent: 'center',
    ...shadows.primaryButton,
  },
  countText: {
    color: colors.pureWhite,
    fontSize: 20,
    fontWeight: '800',
  },
  statusStrong: {
    color: colors.brown,
    fontWeight: '800',
  },
  mutedSmall: {
    color: colors.muted,
    marginTop: 2,
  },
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    gap: 12,
  },
  interestCard: {
    width: '48%',
    minHeight: 118,
    borderRadius: 22,
    padding: 14,
    justifyContent: 'space-between',
    borderWidth: 3,
    borderColor: 'transparent',
    ...shadows.card,
  },
  interestCardSelected: {
    borderColor: colors.yellow,
  },
  interestCheck: {
    alignSelf: 'flex-end',
    width: 34,
    height: 34,
    borderRadius: 17,
    backgroundColor: 'rgba(255,254,250,0.92)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  interestLabel: {
    fontWeight: '800',
    lineHeight: 20,
  },
  stickyFooter: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    paddingHorizontal: 18,
    paddingTop: 12,
    backgroundColor: 'rgba(255, 254, 250, 0.96)',
    borderTopWidth: 1,
    borderTopColor: colors.line,
    gap: 10,
  },
  previewRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  miniBubbles: {
    width: 46,
    height: 40,
    position: 'relative',
  },
  miniBubble: {
    position: 'absolute',
    borderRadius: 999,
  },
  questionBlock: {
    backgroundColor: colors.white,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 16,
    gap: 12,
  },
  questionTitle: {
    color: colors.brown,
    fontWeight: '800',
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
    paddingTop: 4,
  },
  toggleText: {
    flex: 1,
    color: colors.ink,
    fontWeight: '600',
    lineHeight: 20,
  },
})
