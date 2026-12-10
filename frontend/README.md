# Bubbles Frontend Web (React + Vite + Tailwind CSS)

Interface Web do **Bubbles** para descoberta de **Locais Verificados**, interpretação de **Intenções de Encontro** (por texto livre ou voz), auditoria transparente de score (Contrato 4) e gestão de **Slots de Pareamento** e **Encontros** em Brasília (DF).

---

## 🛠️ Stack

- **React 19** + **TypeScript**
- **Vite 8** (dev server, proxy `/api` e build de produção)
- **Tailwind CSS 4** (`@tailwindcss/vite`)

---

## 📋 Pré-requisitos e Configuração

- **Node.js 20+** e **npm**
- Backend REST rodando localmente ou acessível via URL (por padrão, o frontend consome o prefixo `/api`, configurável via variável de ambiente):

```env
# Opcional — padrão: /api
VITE_API_BASE_URL=http://localhost:8000/api
```

> O backend FastAPI chega pelo PR #22; o proxy `/api` em `vite.config.ts` e o envio do token de login (as rotas `/api/meetings/*` exigem `Authorization: Bearer`) vêm da branch `feat/deploy-iac`.

---

## ▶️ Scripts Disponíveis

```bash
# Instalar dependências
npm install

# Iniciar servidor de desenvolvimento (http://localhost:5173)
npm run dev

# Verificar tipagem TypeScript estrita
npm run typecheck

# Gerar build de produção (dist/)
npm run build

# Pré-visualizar build de produção localmente (http://localhost:4173)
npm run preview
```

---

## 🧭 Telas e Fluxo do Membro

1. **Boas-vindas, Login e Cadastro (`AuthScreens.tsx`):** ingresso do Membro, recuperação de senha e modais de Termos de Uso e Privacidade (LGPD).
2. **Onboarding & Perfil Base (`OnboardingScreens.tsx`, `ProfileScreen.tsx`):** definição de interesses, sociabilidade, estilo de conversa, **Acessibilidade Física** (acesso plano / PCD), **Tolerância Sensorial** (baixo, moderado, indiferente), modo de texto ampliado e acompanhamento de pontos de compromisso / **No-Show**.
3. **Descoberta (`DiscoveryScreens.tsx`):**
   - **Home:** entrada de **Intenção de Encontro** em linguagem natural (com suporte a captura de voz via `SpeechRecognition` do navegador), sugestões de exemplo e recomendações **Zero-Turn** (3 categorias distintas aderentes ao Perfil Base).
   - **Confirm:** revisão e edição dos filtros extraídos pelo NLU antes da busca, ou exibição de **Abstenção Segura** (RNF01) para pedidos fora de escopo/inviáveis.
   - **Recommendations:** visualização do Top-3 de **Locais Verificados** com endereço, distância, nível de ruído, acessibilidade, link oficial do OpenStreetMap e modal de **Auditoria do Ranking (Contrato 4)** com decomposição dos fatores de score.
4. **Encontros & Pós-Encontro (`MeetingScreens.tsx`):**
   - **PairingSlot:** acompanhamento do **Slot de Pareamento** (3 a 8 Membros) e opção de **Desistência Prévia** sem penalidade.
   - **Meeting & Meetings:** visualização da **Pauta Quebra-Gelo** (3 tópicos), **Check-in Final** e lista de Encontros.
   - **Feedback:** avaliação pós-Encontro (satisfação, segurança, presença efetiva e registro de incidentes).

---

## 🔌 Contratos HTTP Consumidos (`src/services/api.ts`)

| Função | Método & Rota | Finalidade |
| :--- | :--- | :--- |
| `interpretIntent` | `POST /api/intent` | Envia texto livre + `MemberProfile` para o NLU e recebe `InterpretedIntent` |
| `fetchRecommendations` | `POST /api/recommendations` | Busca híbrida paginada (`intent`, `pageOffset`) retornando `VerifiedVenue[]` |
| `fetchZeroTurnRecommendations` | `POST /api/recommendations/zero-turn` | Sugestões prontas baseadas no `MemberProfile` |
| `joinPairingSlot` | `POST /api/meetings/slots` | Aloca o Membro em um **Slot de Pareamento** no Local Verificado |
| `confirmCheckin` | `POST /api/meetings/{id}/checkin` | Confirma presença na janela de **Check-in Final** |
| `cancelEarly` | `POST /api/meetings/{id}/cancel-early` | Registra **Desistência Prévia** antes do fechamento do quórum |
| `submitFeedback` | `POST /api/meetings/{id}/feedback` | Envia avaliação pós-Encontro |
