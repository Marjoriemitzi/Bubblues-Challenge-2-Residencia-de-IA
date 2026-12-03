import { useEffect, useState, type ReactNode } from 'react'
import {
  ActivityIndicator,
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
  type StyleProp,
  type ViewStyle,
} from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { openExternalLink } from '../services/nativeFeatures'
import { useApp } from '../state/AppContext'
import { colors, radii, shadows, useTypography } from '../theme/tokens'
import { formatWheelchairLabel, type VerifiedVenue } from '../types/bubblesData'
import { Icon, Logo } from './Icons'

export function PrimaryButton({
  label,
  onPress,
  disabled = false,
  loading = false,
  icon,
  style,
}: {
  label: string
  onPress: () => void
  disabled?: boolean
  loading?: boolean
  icon?: ReactNode
  style?: StyleProp<ViewStyle>
}) {
  const type = useTypography()
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled || loading}
      onPress={onPress}
      style={({ pressed }) => [
        styles.primaryButton,
        (disabled || loading) && styles.primaryButtonDisabled,
        pressed && !disabled && !loading && styles.pressedScale,
        style,
      ]}
    >
      {loading ? (
        <ActivityIndicator color={colors.pureWhite} size="small" />
      ) : (
        <>
          <Text style={[styles.primaryButtonText, { fontSize: type.body }]}>{label}</Text>
          {icon}
        </>
      )}
    </Pressable>
  )
}

export function SecondaryButton({
  label,
  onPress,
  disabled = false,
  iconLeft,
  iconRight,
  style,
}: {
  label: string
  onPress: () => void
  disabled?: boolean
  iconLeft?: ReactNode
  iconRight?: ReactNode
  style?: StyleProp<ViewStyle>
}) {
  const type = useTypography()
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.secondaryButton,
        disabled && { opacity: 0.5 },
        pressed && !disabled && styles.pressedSoft,
        style,
      ]}
    >
      {iconLeft}
      <Text style={[styles.secondaryButtonText, { fontSize: type.label }]}>{label}</Text>
      {iconRight}
    </Pressable>
  )
}

export function TextButton({
  label,
  onPress,
  color = colors.brown,
  fontSize,
  style,
}: {
  label: string
  onPress: () => void
  color?: string
  fontSize?: number
  style?: StyleProp<ViewStyle>
}) {
  const type = useTypography()
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      hitSlop={8}
      style={({ pressed }) => [pressed && { opacity: 0.7 }, style]}
    >
      <Text
        style={[
          styles.textButtonText,
          { color, fontSize: fontSize ?? type.small },
        ]}
      >
        {label}
      </Text>
    </Pressable>
  )
}

export function BackButton({ onPress }: { onPress: () => void }) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel="Voltar"
      onPress={onPress}
      style={({ pressed }) => [styles.backButton, pressed && styles.pressedSoft]}
    >
      <Icon name="arrow" size={20} color={colors.brown} rotateDeg={180} />
    </Pressable>
  )
}

export function FlowHeader({
  onBack,
  right,
}: {
  onBack: () => void
  right?: ReactNode
}) {
  const insets = useSafeAreaInsets()
  return (
    <View style={[styles.flowHeader, { paddingTop: Math.max(insets.top, 12) }]}>
      <View style={styles.flowHeaderSide}>
        <BackButton onPress={onBack} />
      </View>
      <Logo />
      <View style={[styles.flowHeaderSide, { alignItems: 'flex-end' }]}>{right}</View>
    </View>
  )
}

export function Chip({
  label,
  active = false,
  onPress,
  icon,
}: {
  label: string
  active?: boolean
  onPress: () => void
  icon?: ReactNode
}) {
  const type = useTypography()
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected: active }}
      onPress={onPress}
      style={({ pressed }) => [
        styles.chip,
        active && styles.chipActive,
        pressed && styles.pressedSoft,
      ]}
    >
      {icon}
      <Text
        style={[
          styles.chipText,
          { fontSize: type.small },
          active && styles.chipTextActive,
        ]}
      >
        {label}
      </Text>
    </Pressable>
  )
}

export function AppHeader({ onProfile }: { onProfile: () => void }) {
  const insets = useSafeAreaInsets()
  const type = useTypography()
  const {
    profile,
    nextUpcomingMeeting,
    showNotifications,
    toggleNotifications,
    closeNotifications,
  } = useApp()

  return (
    <>
      <View style={[styles.topbar, { paddingTop: Math.max(insets.top, 10) }]}>
        <Logo />
        <View style={styles.topbarActions}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Notificações"
            onPress={toggleNotifications}
            style={({ pressed }) => [styles.notifButton, pressed && styles.pressedSoft]}
          >
            <Icon name="sparkle" size={18} color={colors.brown} />
            <View style={styles.notifDot} />
          </Pressable>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Abrir perfil"
            onPress={onProfile}
            style={({ pressed }) => [styles.avatarButton, pressed && styles.pressedSoft]}
          >
            <Text style={[styles.avatarText, { fontSize: type.caption }]}>{profile.initials}</Text>
          </Pressable>
        </View>
      </View>

      <Modal
        visible={showNotifications}
        transparent
        animationType="fade"
        onRequestClose={closeNotifications}
      >
        <Pressable style={styles.modalBackdrop} onPress={closeNotifications}>
          <Pressable style={styles.modalCard} onPress={() => {}}>
            <View style={styles.modalHeader}>
              <Text style={[styles.modalTitle, { fontSize: type.h2 }]}>Notificações</Text>
              <SecondaryButton
                label="Fechar"
                onPress={closeNotifications}
                style={{ minHeight: 40, paddingHorizontal: 14 }}
              />
            </View>
            <View style={styles.notifItem}>
              {nextUpcomingMeeting && nextUpcomingMeeting.status === 'confirmado' ? (
                <>
                  <Text style={[styles.notifItemTitle, { fontSize: type.label }]}>
                    Check-in Final disponível em breve
                  </Text>
                  <Text style={[styles.notifItemBody, { fontSize: type.small }]}>
                    {nextUpcomingMeeting.venue.name} ({nextUpcomingMeeting.venue.time}). Confirme
                    30 a 60 min antes para manter o quórum mínimo de 3 pessoas.
                  </Text>
                </>
              ) : nextUpcomingMeeting && nextUpcomingMeeting.status === 'em_formacao' ? (
                <>
                  <Text style={[styles.notifItemTitle, { fontSize: type.label }]}>
                    Slot de Pareamento em formação
                  </Text>
                  <Text style={[styles.notifItemBody, { fontSize: type.small }]}>
                    {nextUpcomingMeeting.venue.name}: {nextUpcomingMeeting.slotMembersCount} de 3
                    Membros necessários já aderiram.
                  </Text>
                </>
              ) : (
                <>
                  <Text style={[styles.notifItemTitle, { fontSize: type.label }]}>
                    Tudo tranquilo por aqui
                  </Text>
                  <Text style={[styles.notifItemBody, { fontSize: type.small }]}>
                    Quando você entrar em um Slot de Pareamento, enviaremos avisos 24h, 2h e 30 min
                    antes.
                  </Text>
                </>
              )}
            </View>
          </Pressable>
        </Pressable>
      </Modal>
    </>
  )
}

export function ToastBanner() {
  const { toast, dismissToast } = useApp()
  const insets = useSafeAreaInsets()
  const type = useTypography()

  if (!toast) return null

  return (
    <Pressable
      onPress={dismissToast}
      accessibilityRole="alert"
      style={[styles.toastBanner, { top: Math.max(insets.top + 8, 20) }]}
    >
      <Icon name="sparkle" size={18} color={colors.yellow} />
      <Text style={[styles.toastText, { fontSize: type.small }]}>{toast}</Text>
    </Pressable>
  )
}

export function LegalModal() {
  const { legalTab, closeLegal } = useApp()
  const type = useTypography()
  const [active, setActive] = useState<'terms' | 'privacy'>(legalTab ?? 'terms')

  useEffect(() => {
    if (legalTab) setActive(legalTab)
  }, [legalTab])

  if (!legalTab) return null

  return (
    <Modal visible transparent animationType="slide" onRequestClose={closeLegal}>
      <View style={styles.modalBackdrop}>
        <View style={styles.modalCard}>
          <View style={styles.modalHeader}>
            <Logo />
            <SecondaryButton
              label="Fechar"
              onPress={closeLegal}
              style={{ minHeight: 42, paddingHorizontal: 14 }}
            />
          </View>

          <View style={styles.tabRow}>
            <Pressable
              onPress={() => setActive('terms')}
              style={[styles.tabButton, active === 'terms' && styles.tabButtonActive]}
            >
              <Text
                style={[
                  styles.tabButtonText,
                  { fontSize: type.small },
                  active === 'terms' && styles.tabButtonTextActive,
                ]}
              >
                Termos de Uso
              </Text>
            </Pressable>
            <Pressable
              onPress={() => setActive('privacy')}
              style={[styles.tabButton, active === 'privacy' && styles.tabButtonActive]}
            >
              <Text
                style={[
                  styles.tabButtonText,
                  { fontSize: type.small },
                  active === 'privacy' && styles.tabButtonTextActive,
                ]}
              >
                Privacidade (LGPD)
              </Text>
            </Pressable>
          </View>

          <ScrollView style={{ maxHeight: 380 }} showsVerticalScrollIndicator={false}>
            {active === 'terms' ? (
              <View style={styles.legalBody}>
                <Text style={[styles.legalTitle, { fontSize: type.h3 }]}>
                  Regras da comunidade Bubbles
                </Text>
                <Text style={[styles.legalParagraph, { fontSize: type.small }]}>
                  • <Text style={styles.bold}>Encontros presenciais gratuitos:</Text> conectamos
                  grupos de 3 a 8 pessoas em espaços públicos ou comerciais verificados no DF.
                </Text>
                <Text style={[styles.legalParagraph, { fontSize: type.small }]}>
                  • <Text style={styles.bold}>Compromisso e Quórum Mínimo:</Text> desistências antes
                  do Check-in Final (30 a 60 min antes) são livres de penalidade. Faltas após
                  confirmação final geram alerta de No-Show.
                </Text>
                <Text style={[styles.legalParagraph, { fontSize: type.small }]}>
                  • <Text style={styles.bold}>Sem intermediação financeira ou de transporte:</Text>{' '}
                  o Bubbles facilita apenas a organização logística do encontro.
                </Text>
              </View>
            ) : (
              <View style={styles.legalBody}>
                <Text style={[styles.legalTitle, { fontSize: type.h3 }]}>
                  Proteção de Dados e Minimização (RNF02)
                </Text>
                <Text style={[styles.legalParagraph, { fontSize: type.small }]}>
                  • <Text style={styles.bold}>Textos livres são efêmeros:</Text> pedidos digitados
                  ou falados são convertidos em filtros estruturados na memória e imediatamente
                  descartados.
                </Text>
                <Text style={[styles.legalParagraph, { fontSize: type.small }]}>
                  • <Text style={styles.bold}>Sem perfilamento clínico:</Text> armazenamos apenas
                  interesses gerais, acessibilidade física objetiva e tolerância sensorial.
                </Text>
                <Text style={[styles.legalParagraph, { fontSize: type.small }]}>
                  • <Text style={styles.bold}>Você no controle:</Text> pode alterar ou remover suas
                  preferências a qualquer momento na aba Perfil.
                </Text>
              </View>
            )}
          </ScrollView>
        </View>
      </View>
    </Modal>
  )
}

export function EvidenceModal({
  venue,
  onClose,
}: {
  venue: VerifiedVenue | null
  onClose: () => void
}) {
  const type = useTypography()
  if (!venue) return null

  const { scoreDecomposition: sd } = venue
  const factors = [
    { label: 'Similaridade vetorial (40%)', value: sd.vector },
    { label: 'Proximidade física (25%)', value: sd.distance },
    { label: 'Reputação Google + App (15%)', value: sd.reputation },
    { label: 'Compatibilidade de tags OSM (20%)', value: sd.compatibility },
  ]

  return (
    <Modal visible transparent animationType="slide" onRequestClose={onClose}>
      <View style={styles.modalBackdrop}>
        <View style={styles.modalCard}>
          <View style={styles.modalHeader}>
            <View style={{ flex: 1, paddingRight: 10 }}>
              <Text style={[styles.eyebrow, { fontSize: type.eyebrow }]}>
                Auditoria do Ranking (Contrato 4)
              </Text>
              <Text style={[styles.modalTitle, { fontSize: type.h2 }]}>{venue.name}</Text>
            </View>
            <SecondaryButton
              label="Fechar"
              onPress={onClose}
              style={{ minHeight: 42, paddingHorizontal: 14 }}
            />
          </View>

          <ScrollView style={{ maxHeight: 420 }} showsVerticalScrollIndicator={false}>
            <Text style={[styles.legalParagraph, { fontSize: type.small, marginBottom: 14 }]}>
              Score composto: <Text style={styles.bold}>{Math.round(sd.total * 100)}%</Text> ·
              Reputação: Google {venue.googleRating} (peso 0,4) + App {venue.appRating} (peso 0,6).
            </Text>

            <View style={{ gap: 12, marginBottom: 16 }}>
              {factors.map((f) => {
                const pct = Math.min(100, Math.round((f.value / 0.4) * 100))
                return (
                  <View key={f.label} style={{ gap: 5 }}>
                    <View style={styles.evidenceLabels}>
                      <Text style={{ color: colors.ink, fontSize: type.small, flex: 1 }}>
                        {f.label}
                      </Text>
                      <Text style={{ color: colors.brown, fontWeight: '800', fontSize: type.small }}>
                        {f.value.toFixed(2)}
                      </Text>
                    </View>
                    <View style={styles.evidenceTrack}>
                      <View style={[styles.evidenceFill, { width: `${pct}%` }]} />
                    </View>
                  </View>
                )
              })}
            </View>

            <View style={styles.verifiedBox}>
              <Icon name="shield" size={18} color={colors.orange} />
              <View style={{ flex: 1, gap: 4 }}>
                <Text style={{ color: colors.muted, fontSize: type.caption, lineHeight: 18 }}>
                  <Text style={styles.bold}>Grounding OpenStreetMap:</Text> {venue.address} ·{' '}
                  {formatWheelchairLabel(venue.wheelchair)} · ruído {venue.noiseLevel}
                </Text>
                <Pressable onPress={() => openExternalLink(venue.osmUrl)}>
                  <Text
                    style={{
                      color: colors.orange,
                      fontWeight: '800',
                      textDecorationLine: 'underline',
                      fontSize: type.caption,
                    }}
                  >
                    {venue.osmLabel}
                  </Text>
                </Pressable>
              </View>
            </View>
          </ScrollView>
        </View>
      </View>
    </Modal>
  )
}

const styles = StyleSheet.create({
  primaryButton: {
    minHeight: 54,
    borderRadius: 18,
    paddingHorizontal: 22,
    backgroundColor: colors.orange,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
    ...shadows.primaryButton,
  },
  primaryButtonDisabled: {
    backgroundColor: colors.disabled,
    shadowOpacity: 0,
    elevation: 0,
  },
  primaryButtonText: {
    color: colors.pureWhite,
    fontWeight: '800',
  },
  secondaryButton: {
    minHeight: 52,
    borderRadius: 18,
    paddingHorizontal: 18,
    backgroundColor: colors.white,
    borderWidth: 2,
    borderColor: colors.line,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  secondaryButtonText: {
    color: colors.brown,
    fontWeight: '800',
  },
  textButtonText: {
    fontWeight: '800',
    textDecorationLine: 'underline',
  },
  backButton: {
    width: 44,
    height: 44,
    borderRadius: 22,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.pureWhite,
    alignItems: 'center',
    justifyContent: 'center',
  },
  flowHeader: {
    minHeight: 74,
    paddingBottom: 12,
    paddingHorizontal: 18,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
    backgroundColor: colors.creamSoft,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  flowHeaderSide: {
    width: 60,
    alignItems: 'flex-start',
  },
  chip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: radii.pill,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.white,
  },
  chipActive: {
    backgroundColor: colors.orange,
    borderColor: colors.orange,
  },
  chipText: {
    color: colors.brown,
    fontWeight: '700',
  },
  chipTextActive: {
    color: colors.pureWhite,
  },
  pressedScale: {
    transform: [{ scale: 0.985 }],
    opacity: 0.94,
  },
  pressedSoft: {
    opacity: 0.78,
  },
  topbar: {
    paddingHorizontal: 20,
    paddingBottom: 12,
    backgroundColor: colors.creamSoft,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  topbarActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  notifButton: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: colors.cream,
    alignItems: 'center',
    justifyContent: 'center',
    position: 'relative',
  },
  notifDot: {
    position: 'absolute',
    right: 9,
    top: 9,
    width: 9,
    height: 9,
    borderRadius: 5,
    backgroundColor: colors.orange,
    borderWidth: 2,
    borderColor: colors.pureWhite,
  },
  avatarButton: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: colors.brown,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarText: {
    color: colors.pureWhite,
    fontWeight: '800',
  },
  toastBanner: {
    position: 'absolute',
    left: 16,
    right: 16,
    zIndex: 999,
    borderRadius: 16,
    backgroundColor: colors.brown,
    paddingHorizontal: 16,
    paddingVertical: 12,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    ...shadows.floatingBar,
  },
  toastText: {
    flex: 1,
    color: colors.creamSoft,
    fontWeight: '700',
  },
  modalBackdrop: {
    flex: 1,
    backgroundColor: 'rgba(26, 23, 21, 0.56)',
    justifyContent: 'center',
    padding: 18,
  },
  modalCard: {
    backgroundColor: colors.creamSoft,
    borderRadius: radii.xl,
    padding: 20,
    borderWidth: 1,
    borderColor: colors.line,
    ...shadows.card,
  },
  modalHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 14,
  },
  modalTitle: {
    color: colors.brown,
    fontWeight: '800',
  },
  notifItem: {
    backgroundColor: colors.white,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 14,
    gap: 6,
  },
  notifItemTitle: {
    color: colors.brown,
    fontWeight: '800',
  },
  notifItemBody: {
    color: colors.muted,
    lineHeight: 20,
  },
  tabRow: {
    flexDirection: 'row',
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
    marginBottom: 14,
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
  tabButtonText: {
    color: colors.muted,
    fontWeight: '800',
  },
  tabButtonTextActive: {
    color: colors.orange,
  },
  legalBody: {
    gap: 12,
    paddingBottom: 10,
  },
  legalTitle: {
    color: colors.brown,
    fontWeight: '800',
  },
  legalParagraph: {
    color: colors.ink,
    lineHeight: 22,
  },
  bold: {
    fontWeight: '800',
    color: colors.ink,
  },
  eyebrow: {
    color: colors.orange,
    fontWeight: '800',
    letterSpacing: 1.5,
    textTransform: 'uppercase',
    marginBottom: 4,
  },
  evidenceLabels: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: 8,
  },
  evidenceTrack: {
    height: 8,
    borderRadius: 6,
    backgroundColor: colors.line,
    overflow: 'hidden',
  },
  evidenceFill: {
    height: '100%',
    backgroundColor: colors.orange,
    borderRadius: 6,
  },
  verifiedBox: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 10,
    backgroundColor: colors.creamWarm,
    borderRadius: radii.sm,
    padding: 12,
  },
})
