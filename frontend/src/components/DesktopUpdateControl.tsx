import { useState } from 'react'
import { isTauri } from '@tauri-apps/api/core'
import { check, type Update } from '@tauri-apps/plugin-updater'
import { relaunch } from '@tauri-apps/plugin-process'

type UpdateState = 'idle' | 'checking' | 'available' | 'current' | 'installing' | 'error'

export function DesktopUpdateControl() {
  const [state, setState] = useState<UpdateState>('idle')
  const [availableUpdate, setAvailableUpdate] = useState<Update | null>(null)
  const [message, setMessage] = useState('')
  const [downloadedBytes, setDownloadedBytes] = useState(0)
  const [contentLength, setContentLength] = useState<number | undefined>()

  if (!isTauri()) return null

  async function handleCheckForUpdates() {
    if (state === 'checking' || state === 'installing') return

    setState('checking')
    setMessage('Checking for updates…')
    setAvailableUpdate(null)

    if (import.meta.env.DEV) {
      setMessage('Update checks are available in signed AURA releases; this development build cannot check releases.')
      setState('error')
      return
    }

    try {
      const update = await check()
      if (!update) {
        setMessage('AURA is up to date.')
        setState('current')
        return
      }

      setAvailableUpdate(update)
      setMessage(`AURA ${update.version} is ready to install.`)
      setState('available')
    } catch {
      setMessage('Could not check for updates. Check your connection and try again.')
      setState('error')
    }
  }

  async function handleInstallUpdate() {
    if (!availableUpdate || state === 'installing') return

    setState('installing')
    setMessage('Preparing the update…')
    setDownloadedBytes(0)
    setContentLength(undefined)

    try {
      await availableUpdate.downloadAndInstall((event) => {
        if (event.event === 'Started') {
          setContentLength(event.data.contentLength)
          setMessage('Downloading the update…')
        } else if (event.event === 'Progress') {
          setDownloadedBytes((current) => current + event.data.chunkLength)
        } else if (event.event === 'Finished') {
          setMessage('Update downloaded. Restarting AURA…')
        }
      })
      await relaunch()
    } catch {
      setMessage('The update could not be installed. Please try again later.')
      setState('error')
    }
  }

  const progress = contentLength
    ? Math.min(100, Math.round((downloadedBytes / contentLength) * 100))
    : null

  return (
    <div className="desktop-update-control">
      <button
        type="button"
        className="secondary-button desktop-update-check"
        onClick={() => void handleCheckForUpdates()}
        disabled={state === 'checking' || state === 'installing'}
        aria-live="polite"
      >
        {state === 'checking' ? 'Checking…' : 'Check for updates'}
      </button>

      {message && (
        <div className="desktop-update-panel" role="status" aria-live="polite">
          <p>{message}</p>
          {state === 'available' && availableUpdate && (
            <>
              {availableUpdate.body && <p className="desktop-update-notes">{availableUpdate.body}</p>}
              <button
                type="button"
                className="primary-button"
                onClick={() => void handleInstallUpdate()}
              >
                Install and restart
              </button>
            </>
          )}
          {state === 'installing' && (
            <progress
              className="desktop-update-progress"
              value={progress ?? undefined}
              max={100}
              aria-label="Downloading AURA update"
            />
          )}
          {state !== 'checking' && state !== 'installing' && state !== 'available' && (
            <button
              type="button"
              className="text-button desktop-update-dismiss"
              onClick={() => {
                setMessage('')
                setState('idle')
              }}
            >
              Dismiss
            </button>
          )}
        </div>
      )}
    </div>
  )
}
