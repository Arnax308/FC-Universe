import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { ICONS } from './src/lib/icons.js'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), { name: 'icon-names', transformIndexHtml: (html) => html.replace('%ICONS%', ICONS.join(',')) }],
  // The backend lets browsers keep everything in here for good: the names change with the contents
  build: { assetsDir: 'static' },
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
