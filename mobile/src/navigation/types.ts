import type { NavigatorScreenParams } from '@react-navigation/native'

export type MainTabParamList = {
  Home: undefined
  Meetings: undefined
  Profile: undefined
}

export type RootStackParamList = {
  Welcome: undefined
  Login: undefined
  ForgotPassword: undefined
  Signup: undefined
  Preferences: { mode?: 'onboarding' | 'edit' } | undefined
  OnboardingStyle: { mode?: 'onboarding' | 'edit' } | undefined
  MainTabs: NavigatorScreenParams<MainTabParamList> | undefined
  Confirm: undefined
  Recommendations: undefined
  PairingSlot: undefined
  Meeting: undefined
  Feedback: undefined
}
