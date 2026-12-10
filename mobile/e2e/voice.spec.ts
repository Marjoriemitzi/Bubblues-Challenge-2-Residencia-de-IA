import path from 'node:path'
import { expect, test } from '@playwright/test'

// Microfone falso do Chromium tocando um pedido gravado (tests/e2e/fixtures/pedido-voz.wav).
// O expo-audio usa MediaRecorder no web; a transcrição é real (Whisper local na API).
const FAKE_AUDIO = path.resolve(__dirname, '../../tests/e2e/fixtures/pedido-voz.wav')
test.use({
  launchOptions: {
    args: [
      '--use-fake-ui-for-media-stream',
      '--use-fake-device-for-media-stream',
      `--use-file-for-fake-audio-capture=${FAKE_AUDIO}`,
    ],
  },
  permissions: ['geolocation', 'microphone'],
})

test('app: botão Falar → Whisper → texto no campo do pedido', async ({ page }) => {
  test.setTimeout(240_000)
  await page.goto('/')
  await page.getByRole('button', { name: 'Criar minha conta' }).first().click()
  await page.getByPlaceholder('Como você gosta de ser chamado?').fill('Membro Voz App')
  await page.getByPlaceholder('voce@exemplo.com').fill(`mobile-voz-${Date.now()}@example.com`)
  await page.getByPlaceholder('DD/MM/AAAA').fill('15/05/1995')
  await page.getByPlaceholder('Mínimo de 8 caracteres').fill('SenhaForte#2026')
  await page.getByTestId('signup-terms').click()
  await page.getByRole('button', { name: 'Criar minha conta' }).last().click()
  await page.getByRole('button', { name: 'Pular' }).click()
  await page.getByRole('button', { name: 'Salvar Perfil Base e começar' }).click()

  const mic = page.getByTestId('voice-button')
  await mic.click()
  await expect(mic).toContainText('Parar')
  await page.waitForTimeout(10_500) // duração do pedido gravado

  const transcription = page.waitForResponse((r) => r.url().endsWith('/api/intent/transcribe'), { timeout: 180_000 })
  await mic.click()
  const response = await transcription
  expect(response.status()).toBe(200)

  const textarea = page.getByPlaceholder(/Quero um café tranquilo na Asa Sul/)
  await expect(textarea).toHaveValue(/caf[ée]/i)
  await expect(textarea).toHaveValue(/Asa Sul/i)
})
