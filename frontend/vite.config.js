import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: '0.0.0.0', // Bind to all interfaces for Docker forwarding
    watch: {
      usePolling: true // Enables file-watch polling, essential for hot reloading inside Windows WSL/Docker
    }
  }
})
