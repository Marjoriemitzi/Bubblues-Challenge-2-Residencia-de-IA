import path from 'node:path'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Encaminha /api para o backend FastAPI em dev, preview e nos testes E2E.
const apiProxyTarget = process.env.API_PROXY_TARGET || 'http://localhost:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
  server: {
    port: Number(process.env.PORT || 5173),
    proxy: { '/api': apiProxyTarget },
  },
  preview: {
    port: Number(process.env.PORT || 4173),
    proxy: { '/api': apiProxyTarget },
  },
})
