import { copyFile, mkdir } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const pyodidePath = dirname(fileURLToPath(import.meta.resolve('pyodide')))
const outputPath = fileURLToPath(new URL('../public/assets/pyodide/', import.meta.url))
const runtimeFiles = [
  'pyodide.mjs',
  'pyodide.asm.mjs',
  'pyodide.asm.wasm',
  'python_stdlib.zip',
  'pyodide-lock.json',
]

await mkdir(outputPath, { recursive: true })
await Promise.all(runtimeFiles.map((file) => copyFile(join(pyodidePath, file), join(outputPath, file))))
