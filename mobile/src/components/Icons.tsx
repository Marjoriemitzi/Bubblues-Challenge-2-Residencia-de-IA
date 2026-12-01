import { StyleSheet, Text, View } from 'react-native'
import Svg, { Circle, Path, Rect } from 'react-native-svg'
import { colors, useTypography } from '../theme/tokens'

export type IconName =
  | 'arrow'
  | 'calendar'
  | 'check'
  | 'chevron'
  | 'clock'
  | 'edit'
  | 'heart'
  | 'home'
  | 'location'
  | 'menu'
  | 'mic'
  | 'people'
  | 'profile'
  | 'route'
  | 'shield'
  | 'sparkle'
  | 'star'
  | 'sun'

export function Icon({
  name,
  size = 22,
  color = colors.ink,
  filled = false,
  rotateDeg = 0,
}: {
  name: IconName
  size?: number
  color?: string
  filled?: boolean
  rotateDeg?: number
}) {
  const strokeProps = {
    stroke: color,
    strokeWidth: 2,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
  }

  const renderShape = () => {
    switch (name) {
      case 'arrow':
        return (
          <>
            <Path d="M5 12h14" {...strokeProps} />
            <Path d="m13 6 6 6-6 6" {...strokeProps} />
          </>
        )
      case 'calendar':
        return (
          <>
            <Rect x={3} y={5} width={18} height={16} rx={3} fill="none" {...strokeProps} />
            <Path d="M16 3v4M8 3v4M3 10h18" {...strokeProps} />
          </>
        )
      case 'check':
        return <Path d="m5 12 4 4L19 6" {...strokeProps} />
      case 'chevron':
        return <Path d="m9 18 6-6-6-6" {...strokeProps} />
      case 'clock':
        return (
          <>
            <Circle cx={12} cy={12} r={9} fill="none" {...strokeProps} />
            <Path d="M12 7v5l3 2" {...strokeProps} />
          </>
        )
      case 'edit':
        return (
          <>
            <Path d="M13.5 6.5 17.5 10.5" {...strokeProps} />
            <Path d="m4 20 4.2-1 10-10a2.8 2.8 0 0 0-4-4l-10 10Z" fill="none" {...strokeProps} />
          </>
        )
      case 'heart':
        return (
          <Path
            d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.8-7.5 1.1-1.1a5.5 5.5 0 0 0-.1-7.8Z"
            fill={filled ? color : 'none'}
            {...strokeProps}
          />
        )
      case 'home':
        return (
          <>
            <Path d="m3 11 9-8 9 8" {...strokeProps} />
            <Path d="M5 10v10h14V10M9 20v-6h6v6" fill="none" {...strokeProps} />
          </>
        )
      case 'location':
        return (
          <>
            <Path
              d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"
              fill="none"
              {...strokeProps}
            />
            <Circle cx={12} cy={10} r={2.5} fill="none" {...strokeProps} />
          </>
        )
      case 'menu':
        return <Path d="M4 7h16M4 12h16M4 17h16" {...strokeProps} />
      case 'mic':
        return (
          <>
            <Rect x={8} y={3} width={8} height={13} rx={4} fill="none" {...strokeProps} />
            <Path d="M5 11a7 7 0 0 0 14 0M12 18v3" {...strokeProps} />
          </>
        )
      case 'people':
        return (
          <>
            <Circle cx={9} cy={8} r={3} fill="none" {...strokeProps} />
            <Path d="M3 20v-2a6 6 0 0 1 12 0v2" fill="none" {...strokeProps} />
            <Circle cx={17} cy={9} r={2.5} fill="none" {...strokeProps} />
            <Path d="M16 14a5 5 0 0 1 5 5v1" fill="none" {...strokeProps} />
          </>
        )
      case 'profile':
        return (
          <>
            <Circle cx={12} cy={8} r={4} fill="none" {...strokeProps} />
            <Path d="M4 21a8 8 0 0 1 16 0" fill="none" {...strokeProps} />
          </>
        )
      case 'route':
        return (
          <>
            <Circle cx={6} cy={19} r={2} fill="none" {...strokeProps} />
            <Circle cx={18} cy={5} r={2} fill="none" {...strokeProps} />
            <Path d="M8 19h3a3 3 0 0 0 3-3V9a4 4 0 0 1 4-4" fill="none" {...strokeProps} />
          </>
        )
      case 'shield':
        return (
          <>
            <Path
              d="M12 22s8-3.5 8-10V5l-8-3-8 3v7c0 6.5 8 10 8 10Z"
              fill="none"
              {...strokeProps}
            />
            <Path d="m9 12 2 2 4-5" {...strokeProps} />
          </>
        )
      case 'sparkle':
        return (
          <>
            <Path
              d="m12 3 1.5 4.2L18 9l-4.5 1.8L12 15l-1.5-4.2L6 9l4.5-1.8Z"
              fill="none"
              {...strokeProps}
            />
            <Path
              d="m19 15 .8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8Z"
              fill="none"
              {...strokeProps}
            />
          </>
        )
      case 'star':
        return (
          <Path
            d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9Z"
            fill={filled ? color : 'none'}
            {...strokeProps}
          />
        )
      case 'sun':
        return (
          <>
            <Circle cx={12} cy={12} r={4} fill="none" {...strokeProps} />
            <Path
              d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"
              {...strokeProps}
            />
          </>
        )
    }
  }

  return (
    <View
      style={rotateDeg ? { transform: [{ rotate: `${rotateDeg}deg` }] } : undefined}
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
    >
      <Svg width={size} height={size} viewBox="0 0 24 24">
        {renderShape()}
      </Svg>
    </View>
  )
}

export function Logo({ light = false }: { light?: boolean }) {
  const bubbleColor = light ? colors.creamSoft : colors.brown
  return (
    <View style={styles.logo} accessibilityLabel="Bubbles">
      <View style={styles.logoBubbles}>
        <View style={[styles.bubbleOne, { backgroundColor: bubbleColor }]} />
        <View style={[styles.bubbleTwo, { backgroundColor: bubbleColor }]} />
        <View style={[styles.bubbleThree, { backgroundColor: bubbleColor }]} />
      </View>
      <Text style={[styles.logoText, { color: bubbleColor }]}>Bubbles</Text>
    </View>
  )
}

export function Stepper({ step, total = 3 }: { step: number; total?: number }) {
  const type = useTypography()
  return (
    <View style={styles.stepper} accessibilityLabel={`Etapa ${step} de ${total}`}>
      <View style={styles.stepperBars}>
        {Array.from({ length: total }, (_, idx) => idx + 1).map((item) => (
          <View
            key={item}
            style={[
              styles.stepperBar,
              { backgroundColor: item <= step ? colors.orange : colors.line },
            ]}
          />
        ))}
      </View>
      <Text style={[styles.stepperText, { fontSize: type.caption }]}>
        Etapa {step} de {total}
      </Text>
    </View>
  )
}

const styles = StyleSheet.create({
  logo: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  logoBubbles: {
    width: 30,
    height: 28,
    position: 'relative',
  },
  bubbleOne: {
    position: 'absolute',
    width: 20,
    height: 20,
    borderRadius: 10,
    left: 0,
    bottom: 0,
  },
  bubbleTwo: {
    position: 'absolute',
    width: 14,
    height: 14,
    borderRadius: 7,
    right: 0,
    top: 0,
  },
  bubbleThree: {
    position: 'absolute',
    width: 8,
    height: 8,
    borderRadius: 4,
    right: 1,
    bottom: 0,
  },
  logoText: {
    fontSize: 25,
    fontWeight: '800',
    letterSpacing: -0.8,
  },
  stepper: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 22,
    gap: 12,
  },
  stepperBars: {
    flexDirection: 'row',
    gap: 6,
    alignItems: 'center',
  },
  stepperBar: {
    width: 40,
    height: 5,
    borderRadius: 4,
  },
  stepperText: {
    color: colors.muted,
    fontWeight: '700',
  },
})
