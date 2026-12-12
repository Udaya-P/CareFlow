import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Fail if 5173 is taken: the backend CORS allowlist expects this port.
  server: { port: 5173, strictPort: true },
})
