import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'
import { fileURLToPath, URL } from 'node:url'

const proxy = {
  '/api': { target: process.env.API_ORIGIN || 'http://127.0.0.1:8000', changeOrigin: true },
}

function manualChunks(id: string) {
  const pkg = id.split('/node_modules/').at(-1)
  if (!pkg || pkg === id) return
  if (/^(react|react-dom|scheduler|react-router)\//.test(pkg)) return 'react'
  if (/^(prosemirror-|orderedmap\/|rope-sequence\/)/.test(pkg)) return 'prosemirror'
  if (
    /^(@codemirror\/(view|state|commands|autocomplete|language|language-data|lint|search|theme-one-dark)|codemirror|@lezer\/(common|highlight|lr)|style-mod|w3c-keyname)\//.test(
      pkg,
    )
  )
    return 'code-editor'
  if (pkg.startsWith('@milkdown/')) return 'milkdown'
  if (pkg.startsWith('katex/') && !id.includes('/rehype-katex/node_modules/')) return 'editor-math'
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { host: '127.0.0.1', strictPort: true, proxy },
  preview: { host: '127.0.0.1', proxy },
  build: { rollupOptions: { output: { onlyExplicitManualChunks: true, manualChunks } } },
})
