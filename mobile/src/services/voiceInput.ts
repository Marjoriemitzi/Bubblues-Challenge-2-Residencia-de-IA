import {
  AudioModule,
  RecordingPresets,
  setAudioModeAsync,
  useAudioRecorder,
  useAudioRecorderState,
} from 'expo-audio'
import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, transcribeAudio } from './api'

/** Limite de gravação: pedidos curtos bastam e o servidor aceita até ~10 MB. */
export const MAX_RECORDING_MS = 60_000

export type VoiceStatus = 'idle' | 'recording' | 'transcribing'

/**
 * Grava o pedido falado e devolve o texto transcrito pelo Whisper (servidor).
 * O áudio só é usado para interpretação: não é salvo no app nem no servidor (RNF02).
 */
export function useVoiceRequest(onText: (text: string) => void, onError: (message: string) => void) {
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY)
  const recorderState = useAudioRecorderState(recorder, 250)
  const [status, setStatus] = useState<VoiceStatus>('idle')
  const stopping = useRef(false)

  const start = useCallback(async () => {
    try {
      const permission = await AudioModule.requestRecordingPermissionsAsync()
      if (!permission.granted) {
        onError('Permita o acesso ao microfone para falar seu pedido, ou digite no campo acima.')
        return
      }
      await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true })
      await recorder.prepareToRecordAsync()
      recorder.record()
      stopping.current = false
      setStatus('recording')
    } catch {
      setStatus('idle')
      onError('Não foi possível usar o microfone. Você pode digitar seu pedido.')
    }
  }, [recorder, onError])

  const stopAndTranscribe = useCallback(async () => {
    if (stopping.current) return
    stopping.current = true
    setStatus('transcribing')
    try {
      await recorder.stop()
      await setAudioModeAsync({ allowsRecording: false, playsInSilentMode: true }).catch(() => {})
      const uri = recorder.uri
      if (!uri) throw new Error('Gravação sem arquivo')
      const { text } = await transcribeAudio(uri)
      onText(text)
    } catch (error) {
      onError(
        error instanceof ApiError
          ? error.message
          : 'Não consegui transcrever o áudio. Verifique a conexão ou digite seu pedido.',
      )
    } finally {
      setStatus('idle')
    }
  }, [recorder, onText, onError])

  // Para sozinho ao atingir o limite de duração
  useEffect(() => {
    if (status === 'recording' && recorderState.durationMillis >= MAX_RECORDING_MS) {
      void stopAndTranscribe()
    }
  }, [status, recorderState.durationMillis, stopAndTranscribe])

  const toggle = useCallback(() => {
    if (status === 'idle') return start()
    if (status === 'recording') return stopAndTranscribe()
    return undefined
  }, [status, start, stopAndTranscribe])

  return { status, toggle, elapsedMs: recorderState.durationMillis }
}

export function formatElapsed(ms: number): string {
  const total = Math.floor(ms / 1000)
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
}
