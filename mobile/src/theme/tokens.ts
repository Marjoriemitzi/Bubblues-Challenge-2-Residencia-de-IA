import { useMemo } from 'react'
import { useApp } from '../state/AppContext'

export const colors = {
  orange: '#ea6113',
  orangeDark: '#ce4d08',
  tangerine: '#f88f22',
  yellow: '#fbb931',
  cream: '#ffe3b3',
  creamSoft: '#fffaf3',
  creamTint: '#fff2dc',
  creamWarm: '#fff5df',
  creamGold: '#fff3cf',
  creamBanner: '#fff4d8',
  brown: '#2d2a28',
  brownSoft: '#4b4744',
  ink: '#292725',
  muted: '#716c68',
  placeholder: '#a89f98',
  white: '#fffefa',
  pureWhite: '#ffffff',
  line: '#ece2d8',
  lineInput: '#f0ddc4',
  disabled: '#d5c5ba',
  starEmpty: '#ddd4cc',
  asideBody: '#eee8e2',
  asideNote: '#d8d2cd',
  ticketSub: '#ffe6c8',
} as const

export const radii = {
  sm: 12,
  md: 16,
  lg: 20,
  xl: 24,
  xxl: 28,
  pill: 999,
} as const

export const spacing = {
  xs: 6,
  sm: 10,
  md: 16,
  lg: 20,
  xl: 28,
} as const

export const shadows = {
  card: {
    shadowColor: '#2d2a28',
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.08,
    shadowRadius: 18,
    elevation: 4,
  },
  primaryButton: {
    shadowColor: '#ea6113',
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.22,
    shadowRadius: 16,
    elevation: 5,
  },
  floatingBar: {
    shadowColor: '#191716',
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.22,
    shadowRadius: 20,
    elevation: 10,
  },
} as const

export function getScaledTypography(largeText: boolean) {
  const scale = largeText ? 1.12 : 1
  const s = (size: number) => Math.round(size * scale)
  return {
    scale,
    hero: s(36),
    h1: s(30),
    h2: s(22),
    h3: s(17),
    lead: s(16),
    body: s(15),
    label: s(14),
    small: s(13),
    caption: s(12),
    eyebrow: s(11),
  }
}

export function useTypography() {
  const { profile } = useApp()
  return useMemo(() => getScaledTypography(profile.largeText), [profile.largeText])
}
