import { defineConfig } from 'vite'

if (process.env.CF_PAGES === '1' && !process.env.VITE_API_URL) {
  throw new Error('Configure VITE_API_URL no projeto Cloudflare Pages')
}

export default defineConfig({
  server: {
    proxy: {
      '/api': process.env.ERGON_DEV_API_TARGET || 'http://127.0.0.1:5000',
    },
  },
})
