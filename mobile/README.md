# Bubbles Mobile (React Native + Expo)

Aplicativo móvel nativo (Android e iOS) do **Bubbles** — encontros presenciais seguros em pequenos grupos (3 a 8 pessoas) em locais públicos verificados de Brasília (DF).

## Pré-requisitos

- Node.js 20+ e npm
- Para iOS: macOS com Xcode instalado
- Para Android: Android Studio / Android SDK ou Expo Go em dispositivo físico

## Configuração de Ambiente

Crie um arquivo `.env` a partir de `.env.example` apontando para a URL acessível da API do backend (em aparelho físico, use o IP da sua máquina ou uma URL HTTPS):

```bash
cp .env.example .env
```

```env
EXPO_PUBLIC_API_BASE_URL=http://localhost:8000/api
```

## Scripts Disponíveis

```bash
# Instalar dependências
npm install

# Iniciar o servidor Metro / Expo
npm start

# Rodar diretamente no emulador Android ou simulador iOS
npm run android
npm run ios

# Verificar tipagem TypeScript estrita
npm run typecheck
```

## Recursos Nativos Integrados

- **Geolocalização (`expo-location`)**: captura opcional de coordenadas para recomendações próximas e validação de proximidade no Check-in Final.
- **Notificações (`expo-notifications`)**: suporte a lembretes locais de Check-in Final e registro opcional de push token.
- **Compartilhamento e Mapas (`Share`, `expo-clipboard`, `expo-linking`)**: envio nativo do itinerário do encontro e abertura direta da referência OpenStreetMap (`osmUrl`).
- **Persistência & Privacidade (RNF02 / LGPD)**: preferências objetivas do `MemberProfile` são salvas em `AsyncStorage`, credenciais básicas em `expo-secure-store`, e textos livres de intenção (`requestText`) permanecem apenas em memória.

## Build para Distribuição (EAS Build)

```bash
npx eas-cli build --platform android
npx eas-cli build --platform ios
```
