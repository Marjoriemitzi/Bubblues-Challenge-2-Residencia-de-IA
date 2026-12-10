import * as Clipboard from 'expo-clipboard'
import Constants, { ExecutionEnvironment } from 'expo-constants'
import * as Linking from 'expo-linking'
import * as Location from 'expo-location'
import * as Notifications from 'expo-notifications'
import { Platform, Share } from 'react-native'
import type { Coordinates, ScheduledMeeting } from '../types/bubblesData'

export async function requestUserCoordinates(): Promise<Coordinates | null> {
  try {
    const { status } = await Location.requestForegroundPermissionsAsync()
    if (status !== 'granted') {
      return null
    }
    const position = await Location.getCurrentPositionAsync({
      accuracy: Location.Accuracy.Balanced,
    })
    return {
      latitude: position.coords.latitude,
      longitude: position.coords.longitude,
    }
  } catch {
    return null
  }
}

export function configureNotificationHandler(): void {
  try {
    Notifications.setNotificationHandler({
      handleNotification: async () => ({
        shouldShowAlert: true,
        shouldShowBanner: true,
        shouldShowList: true,
        shouldPlaySound: false,
        shouldSetBadge: false,
      }),
    })
  } catch {
    // Ignora se indisponível no ambiente atual
  }
}

/**
 * Expo Go (SDK 53+) não suporta push remoto no Android, e o navegador não gera
 * Expo Push Token. Nesses ambientes o registro é ignorado; lembretes locais
 * (scheduleLocalCheckinReminder) continuam funcionando.
 */
export function supportsRemotePush(): boolean {
  if (Platform.OS === 'web') return false
  return Constants.executionEnvironment !== ExecutionEnvironment.StoreClient
}

export async function registerForPushNotifications(): Promise<string | null> {
  if (!supportsRemotePush()) return null
  try {
    if (Platform.OS === 'android') {
      await Notifications.setNotificationChannelAsync('bubbles-default', {
        name: 'Encontros Bubbles',
        importance: Notifications.AndroidImportance.DEFAULT,
      })
    }

    const existing = await Notifications.getPermissionsAsync()
    let finalStatus = existing.status
    if (finalStatus !== 'granted') {
      const requested = await Notifications.requestPermissionsAsync()
      finalStatus = requested.status
    }
    if (finalStatus !== 'granted') {
      return null
    }

    const projectId =
      Constants.expoConfig?.extra?.eas?.projectId ?? Constants.easConfig?.projectId
    const tokenData = await Notifications.getExpoPushTokenAsync(
      projectId ? { projectId } : undefined,
    )
    return tokenData.data
  } catch {
    // Em Expo Go ou simulador sem projectId EAS, o token remoto pode não estar disponível
    return null
  }
}

export async function scheduleLocalCheckinReminder(meeting: ScheduledMeeting): Promise<boolean> {
  try {
    const existing = await Notifications.getPermissionsAsync()
    let status = existing.status
    if (status !== 'granted') {
      const requested = await Notifications.requestPermissionsAsync()
      status = requested.status
    }
    if (status !== 'granted') {
      return false
    }

    await Notifications.scheduleNotificationAsync({
      content: {
        title: `Lembrete Bubbles: ${meeting.venue.name}`,
        body: `Confira o Check-in Final 30 a 60 min antes (${meeting.venue.time}). Quórum mínimo garantido de 3 pessoas.`,
      },
      trigger: {
        type: Notifications.SchedulableTriggerInputTypes.TIME_INTERVAL,
        seconds: 5,
      },
    })
    return true
  } catch {
    return false
  }
}

export async function shareMeetingItinerary(
  meeting: ScheduledMeeting,
): Promise<'shared' | 'copied' | 'failed'> {
  const { venue } = meeting
  const summary = `Vou a um encontro do Bubbles em ${venue.name} (${venue.address}), ${venue.time}. Local público verificado: ${venue.osmUrl}`

  try {
    const result = await Share.share({
      title: `Encontro Bubbles — ${venue.name}`,
      message: summary,
    })
    if (result.action === Share.sharedAction) {
      return 'shared'
    }
    if (result.action === Share.dismissedAction) {
      return 'shared'
    }
  } catch {
    // Continua para fallback na área de transferência
  }

  try {
    await Clipboard.setStringAsync(summary)
    return 'copied'
  } catch {
    return 'failed'
  }
}

export async function openExternalLink(url: string): Promise<boolean> {
  try {
    const supported = await Linking.canOpenURL(url)
    if (!supported) return false
    await Linking.openURL(url)
    return true
  } catch {
    return false
  }
}
