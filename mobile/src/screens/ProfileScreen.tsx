import type { BottomTabScreenProps } from '@react-navigation/bottom-tabs'
import { CommonActions, type CompositeScreenProps } from '@react-navigation/native'
import type { NativeStackScreenProps } from '@react-navigation/native-stack'
import { useState } from 'react'
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { Icon, type IconName } from '../components/Icons'
import { AppHeader, Chip, SecondaryButton } from '../components/Primitives'
import type { MainTabParamList, RootStackParamList } from '../navigation/types'
import { useApp } from '../state/AppContext'
import { colors, radii, shadows, useTypography } from '../theme/tokens'
import { makeInitials } from '../types/bubblesData'

type ProfileProps = CompositeScreenProps<
  BottomTabScreenProps<MainTabParamList, 'Profile'>,
  NativeStackScreenProps<RootStackParamList>
>

export function ProfileScreen({ navigation }: ProfileProps) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const { profile, sessionEmail, updateProfile, openLegal, signOut, notify } = useApp()
  const [openSection, setOpenSection] = useState<
    'region' | 'privacy' | 'accessibility' | 'name' | null
  >(null)

  const items: Array<{
    id: 'interests' | 'style' | 'region' | 'privacy' | 'accessibility'
    icon: IconName
    title: string
    subtitle: string
  }> = [
    {
      id: 'interests',
      icon: 'heart',
      title: 'Meus interesses',
      subtitle: profile.interests.join(', ') || 'Escolher interesses',
    },
    {
      id: 'style',
      icon: 'people',
      title: 'Estilo de convivência',
      subtitle: `${profile.sociability} · conversas ${profile.conversationStyle.replace('_', ' ')}`,
    },
    {
      id: 'region',
      icon: 'location',
      title: 'Região e deslocamento',
      subtitle: `${profile.region}, Brasília · até ${profile.maxRadiusKm} km`,
    },
    {
      id: 'privacy',
      icon: 'shield',
      title: 'Privacidade e segurança',
      subtitle: 'Minimização de dados (LGPD) e locais verificados',
    },
    {
      id: 'accessibility',
      icon: 'sun',
      title: 'Acessibilidade e conforto sensorial',
      subtitle: `${
        profile.wheelchairRequired ? 'Acesso plano obrigatório' : 'Acesso padrão'
      } · Ruído ${profile.noiseTolerance}${profile.largeText ? ' · Texto ampliado' : ''}`,
    },
  ]

  const handleSignOut = async () => {
    await signOut()
    notify('Sessão encerrada.')
    navigation.dispatch(
      CommonActions.reset({
        index: 0,
        routes: [{ name: 'Welcome' }],
      }),
    )
  }

  return (
    <View style={styles.screen}>
      <AppHeader onProfile={() => {}} />
      <ScrollView
        contentContainerStyle={[
          styles.body,
          { paddingBottom: Math.max(insets.bottom + 110, 120) },
        ]}
        showsVerticalScrollIndicator={false}
      >
        <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>Seu espaço</Text>
        <Text style={[styles.title, { fontSize: type.h1 }]}>
          Perfil e <Text style={styles.accent}>preferências</Text>
        </Text>

        {profile.accountStatus === 'suspenso_temporario' && (
          <View style={styles.alertCard}>
            <View style={styles.rowGap}>
              <View style={styles.roundOrange}>
                <Icon name="shield" size={20} color={colors.pureWhite} />
              </View>
              <Text style={[styles.boldBrown, { fontSize: type.h3, flex: 1 }]}>
                Suspensão temporária por No-Show
              </Text>
            </View>
            <Text style={[styles.mutedSmall, { fontSize: type.small }]}>
              Você acumulou {profile.noShowCount} faltas após confirmar presença no Check-in Final.
              Para proteger os grupos, novos pareamentos ficam pausados por 7 dias. Lembre-se:
              cancelar antes do Check-in Final (Desistência Prévia) nunca gera penalidade.
            </Text>
          </View>
        )}

        <View style={styles.profileSummary}>
          <View style={styles.profileAvatar}>
            <Text style={styles.profileAvatarText}>{profile.initials}</Text>
          </View>
          <View style={{ flex: 1 }}>
            <Text style={[styles.boldBrown, { fontSize: type.h3 }]}>
              {profile.name || 'Membro Bubbles'}
            </Text>
            <Text style={[styles.mutedCaption, { fontSize: type.caption }]}>
              {sessionEmail ? `${profile.since} · ${sessionEmail}` : profile.since}
            </Text>
          </View>
          <Pressable
            onPress={() => setOpenSection((s) => (s === 'name' ? null : 'name'))}
            style={styles.editButton}
          >
            <Icon name="edit" size={16} color={colors.brown} />
            <Text style={[styles.boldBrown, { fontSize: type.caption }]}>Editar</Text>
          </Pressable>
        </View>

        {openSection === 'name' && (
          <View style={styles.settingsPanel}>
            <Text style={[styles.boldBrown, { fontSize: type.label }]}>Editar nome do perfil</Text>
            <TextInput
              style={[styles.input, { fontSize: type.body }]}
              value={profile.name}
              placeholder="Digite seu nome"
              placeholderTextColor={colors.placeholder}
              onChangeText={(text) =>
                updateProfile({
                  ...profile,
                  name: text,
                  initials: makeInitials(text),
                })
              }
            />
          </View>
        )}

        <View style={styles.commitmentCard}>
          <View style={styles.rowGap}>
            <View style={styles.roundYellow}>
              <Icon name="star" size={20} color={colors.brown} />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={[styles.commitmentSub, { fontSize: type.caption }]}>
                Seu nível de comprometimento ({profile.commitmentPoints} pts)
              </Text>
              <Text style={[styles.commitmentTitle, { fontSize: type.h3 }]}>
                {profile.accountStatus === 'suspenso_temporario'
                  ? 'Conta pausada temporariamente'
                  : 'Companhia de confiança'}
              </Text>
            </View>
          </View>
          <Text style={[styles.commitmentSub, { fontSize: type.caption, lineHeight: 19 }]}>
            Desistência prévia antes do Check-in Final é isenta de punição. Apenas faltas após
            confirmação final descontam pontos.
          </Text>
          <View style={styles.progressTrack}>
            <View
              style={[styles.progressFill, { width: `${Math.min(100, profile.commitmentPoints)}%` }]}
            />
          </View>
        </View>

        <View style={styles.settingsList}>
          {items.map((item, idx) => (
            <Pressable
              key={item.id}
              onPress={() => {
                const sectionId = item.id
                if (sectionId === 'interests') {
                  navigation.navigate('Preferences', { mode: 'edit' })
                } else if (sectionId === 'style') {
                  navigation.navigate('OnboardingStyle', { mode: 'edit' })
                } else {
                  setOpenSection((current) => (current === sectionId ? null : sectionId))
                }
              }}
              style={({ pressed }) => [
                styles.settingsRow,
                idx < items.length - 1 && styles.settingsRowBorder,
                pressed && { backgroundColor: colors.creamSoft },
              ]}
            >
              <View style={styles.settingsIcon}>
                <Icon name={item.icon} size={20} color={colors.orange} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={[styles.boldBrown, { fontSize: type.label }]}>{item.title}</Text>
                <Text style={[styles.mutedCaption, { fontSize: type.caption }]} numberOfLines={2}>
                  {item.subtitle}
                </Text>
              </View>
              <Icon name="chevron" size={18} color={colors.brown} />
            </Pressable>
          ))}
        </View>

        {openSection === 'region' && (
          <View style={styles.settingsPanel}>
            <Text style={[styles.boldBrown, { fontSize: type.label }]}>
              Região padrão em Brasília (DF)
            </Text>
            <View style={styles.chipsWrap}>
              {['Asa Sul', 'Asa Norte', 'Plano Piloto'].map((reg) => (
                <Chip
                  key={reg}
                  label={reg}
                  active={profile.region === reg}
                  onPress={() => updateProfile({ ...profile, region: reg })}
                />
              ))}
            </View>
          </View>
        )}

        {openSection === 'privacy' && (
          <View style={styles.settingsPanel}>
            <Text style={[styles.boldBrown, { fontSize: type.label }]}>
              Privacidade por design (LGPD)
            </Text>
            <Text style={[styles.mutedSmall, { fontSize: type.caption }]}>
              Apenas condições objetivas de acessibilidade física e tolerância sensorial ficam
              salvas no seu Perfil Base. Textos livres e relatos enviados no pedido são processados
              em memória e descartados imediatamente após a busca.
            </Text>
            <View style={styles.chipsWrap}>
              <Chip label="Ler Política de Privacidade" onPress={() => openLegal('privacy')} />
              <Chip label="Ler Termos de Uso" onPress={() => openLegal('terms')} />
            </View>
          </View>
        )}

        {openSection === 'accessibility' && (
          <View style={styles.settingsPanel}>
            <Text style={[styles.boldBrown, { fontSize: type.label }]}>
              Acessibilidade Física e Tolerância Sensorial
            </Text>
            <View style={styles.toggleRow}>
              <Switch
                value={profile.wheelchairRequired}
                onValueChange={(val) => updateProfile({ ...profile, wheelchairRequired: val })}
                trackColor={{ false: colors.line, true: colors.orange }}
                thumbColor={colors.pureWhite}
              />
              <Text style={[styles.toggleLabel, { fontSize: type.small }]}>
                Filtrar sempre por locais acessíveis (bloqueia locais com wheelchair=no)
              </Text>
            </View>
            <View style={styles.toggleRow}>
              <Switch
                value={profile.largeText}
                onValueChange={(val) => updateProfile({ ...profile, largeText: val })}
                trackColor={{ false: colors.line, true: colors.orange }}
                thumbColor={colors.pureWhite}
              />
              <Text style={[styles.toggleLabel, { fontSize: type.small }]}>
                Ativar tamanho de texto ampliado
              </Text>
            </View>
            <View style={styles.chipsWrap}>
              {(['baixo', 'moderado', 'indiferente'] as const).map((level) => (
                <Chip
                  key={level}
                  label={`Ruído: ${level}`}
                  active={profile.noiseTolerance === level}
                  onPress={() => updateProfile({ ...profile, noiseTolerance: level })}
                />
              ))}
            </View>
          </View>
        )}

        {sessionEmail && (
          <SecondaryButton label="Sair da conta" onPress={handleSignOut} />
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
  body: {
    paddingHorizontal: 18,
    paddingTop: 20,
    gap: 14,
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
  },
  accent: {
    color: colors.orange,
  },
  alertCard: {
    backgroundColor: colors.white,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.orange,
    padding: 16,
    gap: 10,
  },
  rowGap: {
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
  profileSummary: {
    backgroundColor: colors.white,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 16,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    ...shadows.card,
  },
  profileAvatar: {
    width: 60,
    height: 60,
    borderRadius: 30,
    backgroundColor: colors.orange,
    alignItems: 'center',
    justifyContent: 'center',
  },
  profileAvatarText: {
    color: colors.pureWhite,
    fontSize: 20,
    fontWeight: '800',
  },
  editButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.creamSoft,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 8,
  },
  commitmentCard: {
    backgroundColor: colors.brown,
    borderRadius: radii.xl,
    padding: 18,
    gap: 12,
  },
  commitmentTitle: {
    color: colors.pureWhite,
    fontWeight: '800',
  },
  commitmentSub: {
    color: colors.asideBody,
  },
  progressTrack: {
    height: 7,
    borderRadius: 8,
    backgroundColor: 'rgba(255,255,255,0.18)',
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    backgroundColor: colors.yellow,
    borderRadius: 8,
  },
  settingsList: {
    backgroundColor: colors.white,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.line,
    overflow: 'hidden',
  },
  settingsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 14,
    backgroundColor: colors.pureWhite,
  },
  settingsRowBorder: {
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
  },
  settingsIcon: {
    width: 40,
    height: 40,
    borderRadius: 13,
    backgroundColor: colors.cream,
    alignItems: 'center',
    justifyContent: 'center',
  },
  settingsPanel: {
    backgroundColor: colors.white,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 16,
    gap: 12,
  },
  input: {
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
  boldBrown: {
    color: colors.brown,
    fontWeight: '800',
  },
  mutedCaption: {
    color: colors.muted,
    marginTop: 2,
  },
  mutedSmall: {
    color: colors.muted,
    lineHeight: 20,
  },
})
