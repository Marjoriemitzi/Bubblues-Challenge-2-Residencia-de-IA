import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

// Microfone falso do Chromium tocando um pedido gravado (tests/e2e/fixtures/pedido-voz.wav).
// A transcrição é real: Whisper local na API.
const FAKE_AUDIO = fileURLToPath(new URL('../../tests/e2e/fixtures/pedido-voz.wav', import.meta.url))
test.use({
  launchOptions: {
    args: [
      '--use-fake-ui-for-media-stream',
      '--use-fake-device-for-media-stream',
      `--use-file-for-fake-audio-capture=${FAKE_AUDIO}`,
    ],
  },
  permissions: ['microphone'],
})

test('web: pedido por voz → Whisper → texto no campo do pedido', async ({ page }) => {
  test.setTimeout(240_000)
  await page.goto('/')
  await page.getByRole('button', { name: /Criar minha conta/ }).click()
  await page.getByPlaceholder('Como você gosta de ser chamado?').fill('Membro Voz Web')
  await page.getByPlaceholder('voce@exemplo.com').fill(`web-voz-${Date.now()}@example.com`)
  await page.locator('input[type="date"]').fill('1995-05-15')
  await page.getByPlaceholder('Mínimo de 8 caracteres').fill('SenhaForte#2026')
  await page.locator('.signup-terms input[type="checkbox"]').check()
  await page.getByRole('button', { name: /Criar minha conta/ }).click()
  await page.getByRole('button', { name: 'Pular por agora' }).click()
  await page.getByRole('button', { name: /Salvar Perfil Base e começar/ }).click()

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
  await expect(page.getByRole('button', { name: /Encontrar meu grupo/ })).toBeEnabled()
})
