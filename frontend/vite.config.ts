import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import { tanstackRouter } from '@tanstack/router-plugin/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const API_TARGET = process.env.VITE_API_PROXY_TARGET ?? 'http://localhost:8002'

export default defineConfig({
  plugins: [tanstackRouter({ target: 'react', autoCodeSplitting: true }), react(), tailwindcss()],
  resolve: {
    alias: { '@': path.resolve(__dirname, './src') },
  },
  server: {
    // Match the compose-published frontend port so `mise run dev` (Vite on
    // the host) and `mise run lecture` / `mise run exercise` (nginx in Docker)
    // all serve from the same URL.
    port: 8001,
    proxy: {
      '/api': { target: API_TARGET, changeOrigin: true },
    },
  },
})
