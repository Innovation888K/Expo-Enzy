import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Dev server on an uncommon port; the API proxy points at the Django dev
// server so the frontend can use relative /api paths in every environment.
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 34819,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:34817',
        changeOrigin: true,
      },
      '/static': {
        target: 'http://127.0.0.1:34817',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
})
