export type BrowserCodingLanguage = 'python' | 'javascript'

export type BrowserExecutionResult = {
  stdout: string
  stderr: string
}

export function executeInBrowser(
  language: BrowserCodingLanguage,
  sourceCode: string,
): Promise<BrowserExecutionResult> {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL('./codingWorker.ts', import.meta.url), {
      type: 'module',
    })
    const timeout = window.setTimeout(() => {
      worker.terminate()
      reject(new Error('Execution exceeded the 30-second limit.'))
    }, 30_000)

    worker.onmessage = (event: MessageEvent<BrowserExecutionResult & { error?: string }>) => {
      window.clearTimeout(timeout)
      worker.terminate()
      if (event.data.error) reject(new Error(event.data.error))
      else resolve({ stdout: event.data.stdout, stderr: event.data.stderr })
    }
    worker.onerror = () => {
      window.clearTimeout(timeout)
      worker.terminate()
      reject(new Error('The isolated code runner could not start.'))
    }
    worker.postMessage({ language, sourceCode })
  })
}
