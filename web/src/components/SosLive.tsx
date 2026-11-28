// Après l'envoi d'un SOS : préciser la situation (facultatif), voir si la position part, passer en écran discret.
import { useCallback, useEffect, useRef, useState } from 'react'
import { SITUATION_LABEL } from '../lib/tracking'
import { useNow } from '../lib/useNow'
import { sosApi } from '../services'
import type { Incident, SosSituation, User } from '../services'
import { useTracking } from '../stores/tracking'
import { Icon, type IconName } from './Icon'

const CHOICES: { value: SosSituation; icon: IconName }[] = [
  { value: 'braquage', icon: 'alert' },
  { value: 'enlevement', icon: 'users' },
  { value: 'suivi', icon: 'eye' },
]

/** Écran noir pour ne pas attirer l'attention. L'écran reste allumé : on maintient 1,5 s pour revenir. */
function DiscreetScreen({ onExit }: { onExit: () => void }) {
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const stop = useCallback(() => { if (timer.current) clearTimeout(timer.current); timer.current = null }, [])
  const begin = useCallback(() => { stop(); timer.current = setTimeout(onExit, 1500) }, [onExit, stop])
  useEffect(() => stop, [stop])
  return (
    <button
      autoFocus
      aria-label="Écran discret actif, votre alerte reste en cours. Maintenir 1,5 seconde pour revenir"
      className="fixed inset-0 z-[3000] h-full w-full touch-none select-none bg-black"
      onPointerDown={begin} onPointerUp={stop} onPointerLeave={stop} onPointerCancel={stop}
      onContextMenu={(e) => e.preventDefault()}
      onKeyDown={(e) => { if (e.key === 'Escape') onExit() }}
    >
      <span className="absolute inset-x-0 bottom-6 text-xs text-neutral-700">Maintenir pour revenir</span>
    </button>
  )
}

export function SosLive({ incident, user }: { incident: Incident; user: User }) {
  const { sosId, lastSentAt, problem } = useTracking()
  const now = useNow()
  const [pending, setPending] = useState<SosSituation | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [discreet, setDiscreet] = useState(false)
  const chosen = incident.situation ?? pending

  const choose = async (situation: SosSituation) => {
    setPending(situation)
    setError(null)
    try {
      await sosApi.setSituation(incident.id, situation, user)
    } catch {
      setPending(null)
      setError('Choix non envoyé. Réessayez : votre alerte, elle, est bien partie.')
    }
  }

  const tracking = sosId === incident.id
  const status = problem
    ?? (!tracking ? 'Suivi arrêté.'
      : lastSentAt ? `Position suivie en direct · dernier envoi il y a ${Math.max(0, Math.round((now - lastSentAt) / 1000))} s`
        : 'Recherche de votre position…')

  return (
    <section className="card space-y-3 border-danger/50 p-4" aria-labelledby="situation">
      <div>
        <h2 id="situation" className="font-extrabold">Que se passe-t-il ?</h2>
        <p className="text-xs text-muted">Facultatif : votre alerte est déjà partie.</p>
      </div>
      <div className="grid grid-cols-3 gap-2">
        {CHOICES.map((c) => (
          <button key={c.value} className={`btn !flex-col !gap-1 !px-1 py-3 text-sm ${chosen === c.value ? 'btn-primary' : ''}`} aria-pressed={chosen === c.value} onClick={() => void choose(c.value)}>
            <Icon name={c.icon} size={22} />
            <span>{chosen === c.value && '✓ '}{SITUATION_LABEL[c.value]}</span>
          </button>
        ))}
      </div>
      {error && <p role="alert" className="text-sm font-semibold text-danger"><span aria-hidden="true">⚠</span> {error}</p>}
      <p role="status" aria-live="off" className={`text-sm font-semibold ${problem ? 'text-warn' : tracking && lastSentAt ? 'text-ok' : 'text-muted'}`}>
        <span aria-hidden="true">{problem ? '⚠ ' : tracking && lastSentAt ? '● ' : '○ '}</span>{status}
      </p>
      {tracking && <p className="text-xs text-muted">Gardez cette application ouverte et l'écran allumé : le suivi s'arrête si le téléphone est verrouillé.</p>}
      <button className="btn w-full" onClick={() => setDiscreet(true)}>Écran discret</button>
      {discreet && <DiscreetScreen onExit={() => setDiscreet(false)} />}
    </section>
  )
}
