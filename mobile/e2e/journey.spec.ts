import { expect, test, type Page } from '@playwright/test'

function newMember() {
  const tag = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  return {
    name: 'Membro Mobile E2E',
    email: `mobile-e2e-${tag}@example.com`,
    password: 'SenhaForte#2026',
    birthdate: '15/05/1995',
  }
}

async function signup(page: Page, m: ReturnType<typeof newMember>) {
  await page.goto('/')
  await page.getByRole('button', { name: 'Criar minha conta' }).first().click()
  await page.getByPlaceholder('Como você gosta de ser chamado?').fill(m.name)
  await page.getByPlaceholder('voce@exemplo.com').fill(m.email)
  await page.getByPlaceholder('DD/MM/AAAA').fill(m.birthdate)
  await page.getByPlaceholder('Mínimo de 8 caracteres').fill(m.password)
  await page.getByTestId('signup-terms').click()
  await page.getByRole('button', { name: 'Criar minha conta' }).last().click()
}

test.describe('Jornada do Membro no app (Expo Web)', () => {
  test('cadastro → onboarding → pedido → recomendações → slot → desistência', async ({ page }) => {
    const m = newMember()

    const signupResponse = page.waitForResponse((r) => r.url().endsWith('/api/auth/signup'))
    await signup(page, m)
    expect((await signupResponse).status()).toBe(201)

    // Onboarding: interesses + estilo (persistidos via PUT /api/profile)
    await page.getByRole('button', { name: 'Pular' }).click()
    // Região: busca entre as 35 RAs do DF (sem acento) e grava o nome oficial
    await page.getByLabel('Buscar região do DF').fill('sao sebas')
    await page.getByRole('button', { name: 'São Sebastião' }).click()
    const profileSaved = page.waitForResponse(
      (r) => r.url().endsWith('/api/profile') && r.request().method() === 'PUT',
    )
    await page.getByRole('button', { name: 'Salvar Perfil Base e começar' }).click()
    const profileResponse = await profileSaved
    expect(profileResponse.status()).toBe(200)
    expect((await profileResponse.json()).region).toBe('São Sebastião')

    // Pedido em linguagem natural → NLU
    await page
      .getByPlaceholder(/Quero um café tranquilo na Asa Sul/)
      .fill('Quero um café tranquilo na Asa Sul no sábado à tarde')
    await page.getByRole('button', { name: 'Encontrar meu grupo' }).click()
    const recommendations = page.waitForResponse((r) => r.url().endsWith('/api/recommendations/v2'))
    await page.getByRole('button', { name: 'Está certinho' }).click()

    // Recomendações reais (PostGIS + pgvector + Gate de Auditoria) vindas do seed [E2E]
    const recResponse = await recommendations
    expect(recResponse.status()).toBe(200)
    const result = (await recResponse.json()) as {
      venues: Array<{ placeId: string; name: string; isPublicVerified: boolean; openSlotMembers?: number | null }>
      message?: string | null
      highlightPlaceId?: string | null
    }
    const venues = result.venues
    expect(venues.length).toBeGreaterThan(0)
    expect(venues[0].name).toContain('[E2E]')
    expect(venues.every((v) => v.isPublicVerified)).toBe(true)

    const enterSlot = page.getByRole('button', { name: 'Entrar no Slot de Pareamento' }).first()
    await expect(enterSlot).toBeVisible()
    // Agente de comunicação (texto auditado) e agente de grupo (selo no card em destaque)
    if (result.message) {
      await expect(page.getByTestId('agent-message')).toBeVisible()
    }
    if (result.highlightPlaceId) {
      expect(venues.some((v) => v.placeId === result.highlightPlaceId)).toBe(true)
      await expect(page.getByText('Mais chance de formar grupo')).toHaveCount(1)
    }
    // Slot em formação (o E2E de backend deixa um): o card mostra só quantas pessoas já entraram
    if (venues.some((v) => v.openSlotMembers)) {
      await expect(page.getByText(/(pessoa já entrou|pessoas já entraram)$/).first()).toBeVisible()
    }

    const slotResponse = page.waitForResponse((r) => r.url().endsWith('/api/meetings/slots'))
    await enterSlot.click()
    expect((await slotResponse).status()).toBe(201)

    // Slot em formação (1 Membro) → desistência prévia sem penalidade
    const cancel = page.getByRole('button', { name: 'Desistência prévia (sem penalidade)' })
    await expect(cancel).toBeVisible()
    const cancelResponse = page.waitForResponse((r) => r.url().includes('/cancel-early'))
    await cancel.click()
    expect((await cancelResponse).status()).toBe(200)
  })

  test('sessão persiste após recarregar e login funciona após sair', async ({ page }) => {
    const m = newMember()
    await signup(page, m)
    await page.getByRole('button', { name: 'Pular' }).click()
    await page.getByRole('button', { name: 'Salvar Perfil Base e começar' }).click()
    await expect(page.getByRole('button', { name: 'Encontrar meu grupo' })).toBeVisible()

    // Recarrega: token no storage → GET /api/profile e abas principais
    const profileLoaded = page.waitForResponse(
      (r) => r.url().endsWith('/api/profile') && r.request().method() === 'GET',
    )
    await page.goto('/')
    expect((await profileLoaded).status()).toBe(200)
    await expect(page.getByRole('button', { name: 'Encontrar meu grupo' })).toBeVisible()

    // Login com senha errada mostra o erro do backend
    await page.evaluate(() => window.localStorage.clear())
    await page.goto('/')
    await page.getByRole('button', { name: 'Já tenho conta (Entrar)' }).click()
    await page.getByPlaceholder('voce@exemplo.com').fill(m.email)
    await page.getByPlaceholder('Sua senha (mín. 6 caracteres)').fill('senha-errada')
    await page.getByRole('button', { name: 'Entrar', exact: true }).click()
    await expect(page.getByText('E-mail ou senha inválidos.')).toBeVisible()

    await page.getByPlaceholder('Sua senha (mín. 6 caracteres)').fill(m.password)
    await page.getByRole('button', { name: 'Entrar', exact: true }).click()
    await expect(page.getByRole('button', { name: 'Encontrar meu grupo' })).toBeVisible()
  })
})
