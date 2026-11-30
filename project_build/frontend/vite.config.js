import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The backend runs on :8000; the proxy keeps everything same-origin, so no CORS is needed.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' }, allowedHosts: ['.trycloudflare.com'] },
})
