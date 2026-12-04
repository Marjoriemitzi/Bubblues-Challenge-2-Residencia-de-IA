import { createBottomTabNavigator, type BottomTabBarProps } from '@react-navigation/bottom-tabs'
import {
  NavigationContainer,
  createNavigationContainerRef,
  type LinkingOptions,
} from '@react-navigation/native'
import { createNativeStackNavigator } from '@react-navigation/native-stack'
import * as Linking from 'expo-linking'
import { useEffect, useRef } from 'react'
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { Icon, type IconName } from '../components/Icons'
import { LegalModal, ToastBanner } from '../components/Primitives'
import { ForgotPasswordScreen, LoginScreen, SignupScreen, WelcomeScreen } from '../screens/AuthScreens'
import { ConfirmScreen, HomeScreen, RecommendationsScreen } from '../screens/DiscoveryScreens'
import { FeedbackScreen, MeetingScreen, MeetingsScreen, PairingSlotScreen } from '../screens/MeetingScreens'
import { OnboardingStyleScreen, PreferencesScreen } from '../screens/OnboardingScreens'
import { ProfileScreen } from '../screens/ProfileScreen'
import { useApp } from '../state/AppContext'
import { colors, shadows } from '../theme/tokens'
import type { MainTabParamList, RootStackParamList } from './types'

const Stack = createNativeStackNavigator<RootStackParamList>()
const Tab = createBottomTabNavigator<MainTabParamList>()
const navigationRef = createNavigationContainerRef<RootStackParamList>()

const linking: LinkingOptions<RootStackParamList> = {
  prefixes: ['bubbles://', Linking.createURL('/')],
  config: {
    screens: {
      Welcome: 'welcome',
      MainTabs: {
        screens: {
          Home: 'home',
          Meetings: 'meetings',
          Profile: 'profile',
        },
      },
      Meeting: 'meeting',
      PairingSlot: 'pairing-slot',
    },
  },
}

const TAB_CONFIG: Record<keyof MainTabParamList, { label: string; icon: IconName }> = {
  Home: { label: 'Início', icon: 'home' },
  Meetings: { label: 'Encontros', icon: 'calendar' },
  Profile: { label: 'Perfil', icon: 'profile' },
}

function FloatingTabBar({ state, navigation }: BottomTabBarProps) {
  const insets = useSafeAreaInsets()
  return (
    <View
      pointerEvents="box-none"
      style={[styles.tabBarWrap, { bottom: Math.max(insets.bottom, 14) }]}
    >
      <View style={styles.tabBar}>
        {state.routes.map((route, index) => {
          const focused = state.index === index
          const cfg = TAB_CONFIG[route.name as keyof MainTabParamList]
          const onPress = () => {
            const event = navigation.emit({
              type: 'tabPress',
              target: route.key,
              canPreventDefault: true,
            })
            if (!focused && !event.defaultPrevented) {
              navigation.navigate(route.name)
            }
          }
          return (
            <Pressable
              key={route.key}
              accessibilityRole="tab"
              accessibilityState={{ selected: focused }}
              onPress={onPress}
              style={[styles.tabItem, focused && styles.tabItemActive]}
            >
              <Icon
                name={cfg.icon}
                size={19}
                color={focused ? colors.ink : colors.asideNote}
              />
              <Text style={[styles.tabLabel, focused && styles.tabLabelActive]}>
                {cfg.label}
              </Text>
            </Pressable>
          )
        })}
      </View>
    </View>
  )
}

function MainTabsNavigator() {
  return (
    <Tab.Navigator
      tabBar={(props) => <FloatingTabBar {...props} />}
      screenOptions={{ headerShown: false }}
    >
      <Tab.Screen name="Home" component={HomeScreen} />
      <Tab.Screen name="Meetings" component={MeetingsScreen} />
      <Tab.Screen name="Profile" component={ProfileScreen} />
    </Tab.Navigator>
  )
}

export function RootNavigator() {
  const { ready, sessionEmail } = useApp()
  const previousSession = useRef(sessionEmail)

  // Sessão encerrada fora da tela de Perfil (ex.: token expirado → 401): volta ao Welcome.
  useEffect(() => {
    const hadSession = previousSession.current !== null
    previousSession.current = sessionEmail
    if (hadSession && !sessionEmail && navigationRef.isReady()) {
      navigationRef.reset({ index: 0, routes: [{ name: 'Welcome' }] })
    }
  }, [sessionEmail])

  if (!ready) {
    return (
      <View style={styles.splashLoader}>
        <ActivityIndicator size="large" color={colors.orange} />
      </View>
    )
  }

  return (
    <View style={styles.root}>
      <NavigationContainer ref={navigationRef} linking={linking}>
        <Stack.Navigator
          // Sessão persistida (token + e-mail) abre direto nas abas principais
          initialRouteName={sessionEmail ? 'MainTabs' : 'Welcome'}
          screenOptions={{
            headerShown: false,
            contentStyle: { backgroundColor: colors.creamSoft },
          }}
        >
          <Stack.Screen name="Welcome" component={WelcomeScreen} />
          <Stack.Screen name="Login" component={LoginScreen} />
          <Stack.Screen name="ForgotPassword" component={ForgotPasswordScreen} />
          <Stack.Screen name="Signup" component={SignupScreen} />
          <Stack.Screen name="Preferences" component={PreferencesScreen} />
          <Stack.Screen name="OnboardingStyle" component={OnboardingStyleScreen} />
          <Stack.Screen name="MainTabs" component={MainTabsNavigator} />
          <Stack.Screen name="Confirm" component={ConfirmScreen} />
          <Stack.Screen name="Recommendations" component={RecommendationsScreen} />
          <Stack.Screen name="PairingSlot" component={PairingSlotScreen} />
          <Stack.Screen name="Meeting" component={MeetingScreen} />
          <Stack.Screen name="Feedback" component={FeedbackScreen} />
        </Stack.Navigator>
      </NavigationContainer>
      <ToastBanner />
      <LegalModal />
    </View>
  )
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    backgroundColor: colors.creamSoft,
  },
  splashLoader: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.creamSoft,
  },
  tabBarWrap: {
    position: 'absolute',
    left: 16,
    right: 16,
    alignItems: 'center',
  },
  tabBar: {
    width: '100%',
    maxWidth: 420,
    flexDirection: 'row',
    justifyContent: 'space-around',
    padding: 7,
    borderRadius: 22,
    backgroundColor: 'rgba(45, 42, 40, 0.96)',
    ...shadows.floatingBar,
  },
  tabItem: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    paddingVertical: 11,
    paddingHorizontal: 10,
    borderRadius: 15,
  },
  tabItemActive: {
    backgroundColor: colors.yellow,
  },
  tabLabel: {
    fontSize: 12,
    fontWeight: '800',
    color: colors.asideNote,
  },
  tabLabelActive: {
    color: colors.ink,
  },
})
