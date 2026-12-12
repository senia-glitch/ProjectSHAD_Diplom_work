import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: process.env.API_PROXY_TARGET || 'http://localhost:8000',
        // WebSocket проверяет совпадение Origin с Host браузера.
        changeOrigin: false,
        ws: true,
      },
    },
  },
})
