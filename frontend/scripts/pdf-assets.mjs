import { cpSync, mkdirSync } from 'node:fs'
import { resolve } from 'node:path'
const target = resolve('public/pdf-assets')
mkdirSync(target, { recursive: true })
for (const folder of ['cmaps', 'standard_fonts', 'wasm', 'iccs'])
  cpSync(resolve('node_modules/pdfjs-dist', folder), resolve(target, folder), {
    recursive: true,
    force: true,
  })
