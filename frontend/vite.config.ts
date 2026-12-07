import { fileURLToPath, URL } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The browser talks only to this server; /api is passed on to the backend.
// ws: true lets the live notification connection (/api/v1/ws) through as well.
const proxy = { '/api': { target: process.env.API_URL ?? 'http://127.0.0.1:8000', ws: true } }

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { proxy },
  preview: { proxy },
})
