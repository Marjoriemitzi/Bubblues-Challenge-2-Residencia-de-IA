import { expect, test } from '@playwright/test'

test('web: cadastro → onboarding → pedido → recomendações → slot → sair → login', async ({ page }) => {
  const email = `web-e2e-${Date.now()}@example.com`
  const password = 'SenhaForte#2026'

  await page.goto('/')
  await page.getByRole('button', { name: /Criar minha conta/ }).click()

  await page.getByPlaceholder('Como você gosta de ser chamado?').fill('Membro Web E2E')
  await page.getByPlaceholder('voce@exemplo.com').fill(email)
  await page.locator('input[type="date"]').fill('1995-05-15')
  await page.getByPlaceholder('Mínimo de 8 caracteres').fill(password)
  await page.locator('.signup-terms input[type="checkbox"]').check()
  const signup = page.waitForResponse((r) => r.url().endsWith('/api/auth/signup'))
  await page.getByRole('button', { name: /Criar minha conta/ }).click()
  expect((await signup).status()).toBe(201)

  await page.getByRole('button', { name: 'Pular por agora' }).click()
  // Região: busca entre as 35 RAs do DF (sem acento) e grava o nome oficial
  await page.getByLabel('Buscar região do DF').fill('ceilan')
  await page.getByRole('option', { name: 'Ceilândia' }).click()
  const saved = page.waitForResponse((r) => r.url().endsWith('/api/profile') && r.request().method() === 'PUT')
  await page.getByRole('button', { name: /Salvar Perfil Base e começar/ }).click()
  const savedResponse = await saved
  expect(savedResponse.status()).toBe(200)
  expect((await savedResponse.json()).region).toBe('Ceilândia')

  await page
    .getByPlaceholder(/Quero um café tranquilo na Asa Sul/)
    .fill('Quero um café tranquilo na Asa Sul no sábado à tarde')
  await page.getByRole('button', { name: /Encontrar meu grupo/ }).click()
  const recommendations = page.waitForResponse((r) => r.url().endsWith('/api/recommendations/v2'), { timeout: 90_000 })
  await page.getByRole('button', { name: /Está certinho/ }).click()
  const result = (await (await recommendations).json()) as {
    venues: Array<{ placeId: string; openSlotMembers?: number | null }>
    message?: string | null
    highlightPlaceId?: string | null
  }
  const venues = result.venues
  // Agente de comunicação: a resposta auditada aparece acima dos cards
  if (result.message) {
    await expect(page.getByTestId('agent-message')).toBeVisible({ timeout: 90_000 })
  }
  // Agente de grupo: o card em destaque é um dos cards e ganha o selo
  if (result.highlightPlaceId) {
    expect(venues.some((v) => v.placeId === result.highlightPlaceId)).toBe(true)
    await expect(page.getByTestId('group-highlight')).toHaveCount(1)
  }

  const enter = page.getByRole('button', { name: /Entrar no Slot de Pareamento/ }).first()
  await expect(enter).toBeVisible({ timeout: 90_000 })
  // Slot em formação (o E2E de backend deixa um): o card mostra só quantas pessoas já entraram
  if (venues.some((v) => v.openSlotMembers)) {
    await expect(page.getByTestId('open-slot').first()).toContainText(/já entr(ou|aram)/)
  }
  const slot = page.waitForResponse((r) => r.url().endsWith('/api/meetings/slots'))
  await enter.click()
  expect((await slot).status()).toBe(201)
  await expect(page.getByRole('button', { name: 'Desistência prévia (sem penalidade)' }).first()).toBeVisible()

  // Sessão persiste no reload (token em localStorage → GET /api/profile)
  await page.reload()
  await expect(page.getByRole('button', { name: /Encontrar meu grupo/ })).toBeVisible()

  // Sair e entrar de novo
  await page.evaluate(() => window.localStorage.clear())
  await page.goto('/')
  await page.getByRole('button', { name: 'Já tenho conta (Entrar)' }).click()
  await page.getByPlaceholder('voce@exemplo.com').fill(email)
  await page.getByPlaceholder('Sua senha').fill(password)
  const login = page.waitForResponse((r) => r.url().endsWith('/api/auth/login'))
  await page.getByRole('button', { name: /^Entrar/ }).last().click()
  expect((await login).status()).toBe(200)
  await expect(page.getByRole('button', { name: /Encontrar meu grupo/ })).toBeVisible()
})
