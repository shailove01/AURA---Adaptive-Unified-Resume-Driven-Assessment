/// <reference lib="webworker" />
import { loadPyodide } from 'pyodide'

type RunRequest = { language: 'python' | 'javascript'; sourceCode: string }
type RunResponse = { stdout: string; stderr: string; error?: string }

const send = (value: RunResponse) => self.postMessage(value)

self.onmessage = async (event: MessageEvent<RunRequest>) => {
  const { language, sourceCode } = event.data
  const stdout: string[] = []
  const stderr: string[] = []

  try {
    if (language === 'javascript') {
      const capture = (...values: unknown[]) => stdout.push(values.map(String).join(' '))
      const safeConsole = { log: capture, info: capture, warn: capture, error: (...values: unknown[]) => stderr.push(values.map(String).join(' ')) }
      const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor as new (...args: string[]) => (...values: unknown[]) => Promise<unknown>
      const result = await new AsyncFunction('console', sourceCode)(safeConsole)
      if (result !== undefined) stdout.push(String(result))
    } else {
      const indexURL = new URL(`${import.meta.env.BASE_URL}assets/pyodide/`, self.location.href).href
      const pyodide = await loadPyodide({ indexURL })
      pyodide.setStdout({ batched: (line: string) => stdout.push(line) })
      pyodide.setStderr({ batched: (line: string) => stderr.push(line) })
      await pyodide.runPythonAsync(sourceCode)
    }
    send({ stdout: stdout.join('\n'), stderr: stderr.join('\n') })
  } catch (error) {
    send({ stdout: stdout.join('\n'), stderr: stderr.join('\n'), error: error instanceof Error ? error.message : 'Code execution failed.' })
  }
}
