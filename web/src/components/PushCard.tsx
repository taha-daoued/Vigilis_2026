// Activation des notifications push de l'administrateur, sur cet appareil.
import { useState } from 'react'
import { PUSH_TEXT } from '../lib/pushState'
import { currentPushState, disablePush, enablePush } from '../services/http/push'

export function PushCard() {
  const [state, setState] = useState(currentPushState)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const run = async (action: () => Promise<void>) => {
    setBusy(true)
    setError(null)
    try {
      await action()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Activation impossible.')
    } finally {
      setState(currentPushState())
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2 border-b border-line px-3 py-1.5" role="group" aria-label="Notifications de cet appareil">
      <p className="min-w-0 flex-1 text-xs font-semibold text-muted" aria-live="polite">
        {PUSH_TEXT[state]}
        {error && <span className="block text-danger">{error}</span>}
      </p>
      {state === 'off' && <button className="btn btn-sm btn-primary" disabled={busy} onClick={() => void run(enablePush)}>Activer</button>}
      {state === 'on' && <button className="btn btn-sm" disabled={busy} onClick={() => void run(disablePush)}>Désactiver</button>}
    </div>
  )
}
