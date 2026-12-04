import type { NativeStackScreenProps } from '@react-navigation/native-stack'
import { useState } from 'react'
import {
  Image,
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
import { Icon, Logo } from '../components/Icons'
import {
  BackButton,
  FlowHeader,
  PrimaryButton,
  SecondaryButton,
  TextButton,
} from '../components/Primitives'
import type { RootStackParamList } from '../navigation/types'
import { useApp } from '../state/AppContext'
import { colors, radii, shadows, useTypography } from '../theme/tokens'

const bubblesSymbol = require('../../assets/bubbles-symbol.webp')

export function WelcomeScreen({
  navigation,
}: NativeStackScreenProps<RootStackParamList, 'Welcome'>) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const [showHowItWorks, setShowHowItWorks] = useState(false)

  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={{ paddingBottom: Math.max(insets.bottom + 24, 32) }}
      showsVerticalScrollIndicator={false}
    >
      <View style={[styles.welcomeHero, { paddingTop: Math.max(insets.top + 16, 28) }]}>
        <View style={styles.orbOne} />
        <View style={styles.orbTwo} />
        <View style={styles.orbThree} />
        <View style={styles.heroGlow} />
        <Logo light />
        <Image
          source={bubblesSymbol}
          style={styles.welcomeImage}
          resizeMode="contain"
          accessibilityLabel="Pessoas conectadas por atividades como música, cultura, jogos e cafés"
        />
        <Text style={[styles.heroTagline, { fontSize: type.eyebrow }]}>
          CONEXÕES QUE APROXIMAM
        </Text>
      </View>

      <View style={styles.welcomeBody}>
        <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>
          Encontros reais em Brasília, do seu jeito
        </Text>
        <Text style={[styles.heroTitle, { fontSize: type.hero }]}>
          Gente nova.{'\n'}
          <Text style={styles.accent}>Boas histórias.</Text>
        </Text>
        <Text style={[styles.lead, { fontSize: type.lead }]}>
          A gente forma o grupo e cuida dos detalhes. Você só precisa aparecer.
        </Text>

        <View style={styles.welcomeActions}>
          <PrimaryButton
            label="Quero começar"
            onPress={() => navigation.replace('MainTabs', { screen: 'Home' })}
            icon={<Icon name="arrow" size={20} color={colors.pureWhite} />}
          />
          <SecondaryButton
            label="Criar minha conta"
            onPress={() => navigation.navigate('Signup')}
            iconLeft={<Icon name="profile" size={20} color={colors.brown} />}
          />
        </View>

        <View style={styles.secondaryLinks}>
          <TextButton
            label="Já tenho conta (Entrar)"
            onPress={() => navigation.navigate('Login')}
          />
          <TextButton
            label={showHowItWorks ? 'Ocultar como funciona' : 'Ver como funciona'}
            onPress={() => setShowHowItWorks((open) => !open)}
          />
        </View>

        {showHowItWorks && (
          <View style={styles.infoDrawer}>
            <Text style={[styles.drawerTitle, { fontSize: type.h3 }]}>
              Como funciona em 3 passos simples
            </Text>
            <Text style={[styles.drawerItem, { fontSize: type.small }]}>
              1. <Text style={styles.bold}>Conte do seu jeito:</Text> escreva, fale ou toque numa
              sugestão pronta, sem formulários cansativos.
            </Text>
            <Text style={[styles.drawerItem, { fontSize: type.small }]}>
              2. <Text style={styles.bold}>Locais públicos verificados:</Text> sugerimos apenas
              espaços ativos no OpenStreetMap em Brasília, respeitando acessibilidade e nível de
              ruído.
            </Text>
            <Text style={[styles.drawerItem, { fontSize: type.small }]}>
              3. <Text style={styles.bold}>Pequenos grupos seguros:</Text> formamos grupos de 3 a 8
              pessoas com Check-in Final e Pauta Quebra-Gelo 30 minutos antes.
            </Text>
          </View>
        )}

        <View style={styles.trustRow}>
          <View style={styles.trustItem}>
            <Icon name="shield" size={18} color={colors.orange} />
            <Text style={[styles.trustText, { fontSize: type.caption }]}>
              Locais verificados no DF
            </Text>
          </View>
          <View style={styles.trustItem}>
            <Icon name="people" size={18} color={colors.orange} />
            <Text style={[styles.trustText, { fontSize: type.caption }]}>
              Grupos de 3 a 8 pessoas
            </Text>
          </View>
        </View>
      </View>
    </ScrollView>
  )
}

export function LoginScreen({
  navigation,
}: NativeStackScreenProps<RootStackParamList, 'Login'>) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const { signIn, notify, loading } = useApp()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const canSubmit = email.includes('@') && password.length >= 6 && !loading

  const handleLogin = async () => {
    if (!canSubmit) return
    const error = await signIn(email, password)
    if (error) {
      notify(error)
      return
    }
    navigation.reset({
      index: 0,
      routes: [{ name: 'MainTabs', params: { screen: 'Home' } }],
    })
  }

  return (
    <KeyboardAvoidingView
      style={styles.screen}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <ScrollView
        contentContainerStyle={[
          styles.authContainer,
          {
            paddingTop: Math.max(insets.top + 14, 24),
            paddingBottom: Math.max(insets.bottom + 24, 32),
          },
        ]}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.authTopRow}>
          <BackButton onPress={() => navigation.goBack()} />
          <View style={styles.inlinePrompt}>
            <Text style={[styles.mutedText, { fontSize: type.small }]}>Ainda não tem conta? </Text>
            <TextButton
              label="Criar conta"
              color={colors.orange}
              onPress={() => navigation.replace('Signup')}
            />
          </View>
        </View>

        <View style={styles.authBanner}>
          <Logo light />
          <Text style={[styles.eyebrowLight, { fontSize: type.eyebrow }]}>
            Que bom te ver de volta
          </Text>
          <Text style={[styles.asideTitle, { fontSize: type.h1 }]}>
            Seu grupo está a um <Text style={{ color: colors.yellow }}>clique.</Text>
          </Text>
          <Text style={[styles.asideBody, { fontSize: type.small }]}>
            Entre para acompanhar seus Slots de Pareamento, confirmar presença no Check-in Final e
            descobrir novos locais seguros.
          </Text>
        </View>

        <View style={styles.formSection}>
          <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>Acesso de Membro</Text>
          <Text style={[styles.formTitle, { fontSize: type.h1 }]}>Entrar no Bubbles</Text>
          <Text style={[styles.lead, { fontSize: type.small }]}>
            Use seu e-mail cadastrado para continuar.
          </Text>

          <View style={styles.fieldGroup}>
            <View style={styles.field}>
              <Text style={[styles.fieldLabel, { fontSize: type.small }]}>E-mail</Text>
              <TextInput
                style={[styles.input, { fontSize: type.body }]}
                placeholder="voce@exemplo.com"
                placeholderTextColor={colors.placeholder}
                keyboardType="email-address"
                autoCapitalize="none"
                autoComplete="email"
                value={email}
                onChangeText={setEmail}
              />
            </View>
            <View style={styles.field}>
              <Text style={[styles.fieldLabel, { fontSize: type.small }]}>Senha</Text>
              <TextInput
                style={[styles.input, { fontSize: type.body }]}
                placeholder="Sua senha (mín. 6 caracteres)"
                placeholderTextColor={colors.placeholder}
                secureTextEntry
                autoComplete="password"
                value={password}
                onChangeText={setPassword}
              />
            </View>
          </View>

          <View style={{ alignItems: 'flex-end', marginBottom: 16 }}>
            <TextButton
              label="Esqueci minha senha"
              onPress={() => navigation.navigate('ForgotPassword')}
            />
          </View>

          <PrimaryButton
            label="Entrar"
            disabled={!canSubmit}
            onPress={handleLogin}
            icon={<Icon name="arrow" size={20} color={colors.pureWhite} />}
          />
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  )
}

export function ForgotPasswordScreen({
  navigation,
}: NativeStackScreenProps<RootStackParamList, 'ForgotPassword'>) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const { requestPasswordReset } = useApp()
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)

  const handleSend = async () => {
    if (!email.includes('@')) return
    const ok = await requestPasswordReset(email)
    if (ok) setSent(true)
  }

  return (
    <KeyboardAvoidingView
      style={styles.screen}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <FlowHeader onBack={() => navigation.goBack()} />
      <ScrollView
        contentContainerStyle={[
          styles.flowBody,
          { paddingBottom: Math.max(insets.bottom + 24, 32) },
        ]}
        keyboardShouldPersistTaps="handled"
      >
        <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>Recuperar acesso</Text>
        <Text style={[styles.heroTitle, { fontSize: type.h1 }]}>
          Esqueceu a{'\n'}
          <Text style={styles.accent}>sua senha?</Text>
        </Text>
        <Text style={[styles.lead, { fontSize: type.lead, marginBottom: 24 }]}>
          Informe seu e-mail cadastrado. Enviaremos um link seguro para você definir uma nova senha.
        </Text>

        {!sent ? (
          <View style={styles.fieldGroup}>
            <View style={styles.field}>
              <Text style={[styles.fieldLabel, { fontSize: type.small }]}>E-mail cadastrado</Text>
              <TextInput
                style={[styles.input, { fontSize: type.body }]}
                placeholder="voce@exemplo.com"
                placeholderTextColor={colors.placeholder}
                keyboardType="email-address"
                autoCapitalize="none"
                value={email}
                onChangeText={setEmail}
              />
            </View>
            <PrimaryButton
              label="Enviar link de recuperação"
              disabled={!email.includes('@')}
              onPress={handleSend}
              icon={<Icon name="arrow" size={20} color={colors.pureWhite} />}
            />
          </View>
        ) : (
          <View style={styles.statusCard}>
            <View style={styles.statusHeader}>
              <View style={styles.roundOrange}>
                <Icon name="check" size={20} color={colors.pureWhite} />
              </View>
              <Text style={[styles.statusTitle, { fontSize: type.h3 }]}>
                Verifique sua caixa de entrada
              </Text>
            </View>
            <Text style={[styles.mutedBody, { fontSize: type.small }]}>
              Se <Text style={styles.bold}>{email}</Text> estiver cadastrado, você receberá as
              instruções em instantes.
            </Text>
            <PrimaryButton label="Voltar para o login" onPress={() => navigation.goBack()} />
          </View>
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  )
}

export function SignupScreen({
  navigation,
}: NativeStackScreenProps<RootStackParamList, 'Signup'>) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const { signUp, openLegal, notify, loading } = useApp()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [birthdate, setBirthdate] = useState('')
  const [password, setPassword] = useState('')
  const [terms, setTerms] = useState(false)

  const canSubmit =
    name.trim().length >= 3 &&
    email.includes('@') &&
    password.length >= 8 &&
    birthdate.trim().length >= 8 &&
    terms &&
    !loading

  const handleSignup = async () => {
    if (!canSubmit) return
    const error = await signUp(name, email, password, birthdate)
    if (error) {
      notify(error)
      return
    }
    navigation.navigate('Preferences', { mode: 'onboarding' })
  }

  return (
    <KeyboardAvoidingView
      style={styles.screen}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <ScrollView
        contentContainerStyle={[
          styles.authContainer,
          {
            paddingTop: Math.max(insets.top + 14, 24),
            paddingBottom: Math.max(insets.bottom + 24, 32),
          },
        ]}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.authTopRow}>
          <BackButton onPress={() => navigation.goBack()} />
          <View style={styles.inlinePrompt}>
            <Text style={[styles.mutedText, { fontSize: type.small }]}>Já tem uma conta? </Text>
            <TextButton
              label="Entrar"
              color={colors.orange}
              onPress={() => navigation.replace('Login')}
            />
          </View>
        </View>

        <View style={styles.authBanner}>
          <Logo light />
          <Text style={[styles.eyebrowLight, { fontSize: type.eyebrow }]}>Comece por aqui</Text>
          <Text style={[styles.asideTitle, { fontSize: type.h1 }]}>
            Seu próximo encontro começa com um <Text style={{ color: colors.yellow }}>olá.</Text>
          </Text>
          <View style={styles.asideList}>
            <View style={styles.asideItem}>
              <View style={styles.asideBadge}>
                <Icon name="shield" size={18} color={colors.brown} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={[styles.asideItemTitle, { fontSize: type.small }]}>
                  Você no controle
                </Text>
                <Text style={[styles.asideItemSub, { fontSize: type.caption }]}>
                  Seus textos livres são descartados após a busca (LGPD).
                </Text>
              </View>
            </View>
            <View style={styles.asideItem}>
              <View style={styles.asideBadge}>
                <Icon name="people" size={18} color={colors.brown} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={[styles.asideItemTitle, { fontSize: type.small }]}>
                  Grupos acolhedores
                </Text>
                <Text style={[styles.asideItemSub, { fontSize: type.caption }]}>
                  Encontros de 3 a 8 pessoas, sempre em locais públicos verificados.
                </Text>
              </View>
            </View>
          </View>
        </View>

        <View style={styles.formSection}>
          <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>Crie sua conta</Text>
          <Text style={[styles.formTitle, { fontSize: type.h1 }]}>Que bom ter você por aqui</Text>
          <Text style={[styles.lead, { fontSize: type.small }]}>
            Leva só um minuto. Depois, você conta um pouco mais sobre o que gosta.
          </Text>

          <View style={styles.fieldGroup}>
            <View style={styles.field}>
              <Text style={[styles.fieldLabel, { fontSize: type.small }]}>Nome completo</Text>
              <TextInput
                style={[styles.input, { fontSize: type.body }]}
                placeholder="Como você gosta de ser chamado?"
                placeholderTextColor={colors.placeholder}
                autoComplete="name"
                value={name}
                onChangeText={setName}
              />
            </View>
            <View style={styles.field}>
              <Text style={[styles.fieldLabel, { fontSize: type.small }]}>E-mail</Text>
              <TextInput
                style={[styles.input, { fontSize: type.body }]}
                placeholder="voce@exemplo.com"
                placeholderTextColor={colors.placeholder}
                keyboardType="email-address"
                autoCapitalize="none"
                autoComplete="email"
                value={email}
                onChangeText={setEmail}
              />
            </View>
            <View style={styles.field}>
              <Text style={[styles.fieldLabel, { fontSize: type.small }]}>Data de nascimento</Text>
              <TextInput
                style={[styles.input, { fontSize: type.body }]}
                placeholder="DD/MM/AAAA"
                placeholderTextColor={colors.placeholder}
                keyboardType="numbers-and-punctuation"
                value={birthdate}
                onChangeText={setBirthdate}
              />
            </View>
            <View style={styles.field}>
              <Text style={[styles.fieldLabel, { fontSize: type.small }]}>Crie uma senha</Text>
              <TextInput
                style={[styles.input, { fontSize: type.body }]}
                placeholder="Mínimo de 8 caracteres"
                placeholderTextColor={colors.placeholder}
                secureTextEntry
                value={password}
                onChangeText={setPassword}
              />
            </View>
          </View>

          <View style={styles.termsRow}>
            <Switch
              testID="signup-terms"
              accessibilityLabel="Aceito os Termos de uso e a Política de privacidade"
              value={terms}
              onValueChange={setTerms}
              trackColor={{ false: colors.line, true: colors.orange }}
              thumbColor={colors.pureWhite}
            />
            <View style={styles.termsTextWrap}>
              <Text style={[styles.mutedText, { fontSize: type.caption, lineHeight: 19 }]}>
                Li e aceito os{' '}
                <Text
                  style={styles.inlineLink}
                  onPress={() => openLegal('terms')}
                >
                  Termos de uso
                </Text>{' '}
                e a{' '}
                <Text
                  style={styles.inlineLink}
                  onPress={() => openLegal('privacy')}
                >
                  Política de privacidade
                </Text>
                .
              </Text>
            </View>
          </View>

          <PrimaryButton
            label="Criar minha conta"
            disabled={!canSubmit}
            onPress={handleSignup}
            icon={<Icon name="arrow" size={20} color={colors.pureWhite} />}
          />

          <View style={styles.safetyFootnote}>
            <Icon name="shield" size={16} color={colors.orange} />
            <Text style={[styles.mutedText, { fontSize: type.caption }]}>
              Seus dados ficam protegidos e nunca são vendidos.
            </Text>
          </View>
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  )
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: colors.creamSoft,
  },
  welcomeHero: {
    backgroundColor: colors.brown,
    paddingHorizontal: 24,
    paddingBottom: 28,
    borderBottomLeftRadius: 34,
    borderBottomRightRadius: 34,
    overflow: 'hidden',
    position: 'relative',
    alignItems: 'flex-start',
    gap: 18,
  },
  heroGlow: {
    position: 'absolute',
    width: 320,
    height: 320,
    borderRadius: 160,
    backgroundColor: colors.orange,
    opacity: 0.92,
    right: -90,
    bottom: -150,
  },
  orbOne: {
    position: 'absolute',
    width: 96,
    height: 96,
    borderRadius: 48,
    backgroundColor: colors.yellow,
    right: 28,
    top: 46,
  },
  orbTwo: {
    position: 'absolute',
    width: 24,
    height: 24,
    borderRadius: 12,
    backgroundColor: colors.tangerine,
    right: 20,
    top: 156,
  },
  orbThree: {
    position: 'absolute',
    width: 16,
    height: 16,
    borderRadius: 8,
    backgroundColor: colors.cream,
    left: 26,
    top: 140,
  },
  welcomeImage: {
    width: '88%',
    height: 220,
    alignSelf: 'center',
    borderRadius: 28,
    backgroundColor: '#fee7d3',
    borderWidth: 3,
    borderColor: 'rgba(255, 227, 179, 0.35)',
  },
  heroTagline: {
    color: colors.cream,
    fontWeight: '800',
    letterSpacing: 2,
  },
  welcomeBody: {
    paddingHorizontal: 22,
    paddingTop: 26,
    gap: 12,
  },
  eyebrow: {
    color: colors.orange,
    fontWeight: '800',
    letterSpacing: 1.6,
    textTransform: 'uppercase',
  },
  eyebrowLight: {
    color: colors.yellow,
    fontWeight: '800',
    letterSpacing: 1.6,
    textTransform: 'uppercase',
    marginTop: 12,
  },
  heroTitle: {
    color: colors.ink,
    fontWeight: '800',
    letterSpacing: -0.9,
    lineHeight: 40,
  },
  accent: {
    color: colors.orange,
  },
  lead: {
    color: colors.muted,
    lineHeight: 23,
  },
  welcomeActions: {
    gap: 10,
    marginTop: 6,
  },
  secondaryLinks: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    gap: 12,
    marginTop: 4,
  },
  infoDrawer: {
    marginTop: 8,
    padding: 16,
    borderRadius: radii.lg,
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.line,
    gap: 10,
  },
  drawerTitle: {
    color: colors.brown,
    fontWeight: '800',
  },
  drawerItem: {
    color: colors.muted,
    lineHeight: 20,
  },
  bold: {
    fontWeight: '800',
    color: colors.ink,
  },
  trustRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 16,
    marginTop: 10,
    paddingTop: 16,
    borderTopWidth: 1,
    borderTopColor: colors.line,
  },
  trustItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  trustText: {
    color: colors.muted,
    fontWeight: '700',
  },
  authContainer: {
    paddingHorizontal: 20,
    gap: 20,
  },
  authTopRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  inlinePrompt: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  mutedText: {
    color: colors.muted,
  },
  authBanner: {
    backgroundColor: colors.brown,
    borderRadius: radii.xl,
    padding: 20,
    gap: 8,
  },
  asideTitle: {
    color: colors.pureWhite,
    fontWeight: '800',
    letterSpacing: -0.6,
  },
  asideBody: {
    color: colors.asideBody,
    lineHeight: 21,
  },
  asideList: {
    gap: 12,
    marginTop: 8,
  },
  asideItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  asideBadge: {
    width: 38,
    height: 38,
    borderRadius: 12,
    backgroundColor: colors.yellow,
    alignItems: 'center',
    justifyContent: 'center',
  },
  asideItemTitle: {
    color: colors.pureWhite,
    fontWeight: '800',
  },
  asideItemSub: {
    color: colors.asideNote,
    marginTop: 2,
  },
  formSection: {
    gap: 8,
  },
  formTitle: {
    color: colors.ink,
    fontWeight: '800',
    letterSpacing: -0.6,
  },
  fieldGroup: {
    gap: 14,
    marginTop: 10,
    marginBottom: 8,
  },
  field: {
    gap: 6,
  },
  fieldLabel: {
    color: colors.brown,
    fontWeight: '800',
    marginLeft: 2,
  },
  input: {
    height: 54,
    borderRadius: 15,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.pureWhite,
    paddingHorizontal: 14,
    color: colors.ink,
  },
  termsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    marginVertical: 10,
  },
  termsTextWrap: {
    flex: 1,
  },
  inlineLink: {
    color: colors.orange,
    fontWeight: '800',
    textDecorationLine: 'underline',
  },
  safetyFootnote: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    marginTop: 8,
  },
  flowBody: {
    paddingHorizontal: 20,
    paddingTop: 22,
    gap: 10,
  },
  statusCard: {
    backgroundColor: colors.white,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 20,
    gap: 14,
    ...shadows.card,
  },
  statusHeader: {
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
  statusTitle: {
    flex: 1,
    color: colors.brown,
    fontWeight: '800',
  },
  mutedBody: {
    color: colors.muted,
    lineHeight: 21,
  },
})
