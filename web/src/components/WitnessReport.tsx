// Côté administrateur : regarder la vidéo d'un témoin (à la demande, chaque consultation est journalisée) et décider.
import { useEffect, useState } from 'react'
import { dateTime, TYPE_LABEL } from '../lib/format'
import { aiDetected, usableForTraining, WITNESS_TYPES } from '../lib/report'
import { isMock, reportsApi } from '../services'
import type { AiLevel, Incident, User, Verdict, WitnessType } from '../services'

const VERDICT_TEXT: Record<Verdict, string> = { confirme: '✓ Confirmé', corrige: '✎ Type corrigé', fausse_alerte: '⚑ Fausse alerte' }

const LEVEL: Record<AiLevel, { icon: string; text: string; cls: string }> = {
  detecte: { icon: '▲', text: 'détecté', cls: 'font-bold text-danger' },
  indice: { icon: '◇', text: 'indice faible', cls: 'font-semibold text-warn' },
  rien: { icon: '—', text: 'non détecté', cls: 'text-muted' },
  indisponible: { icon: '⊘', text: 'indisponible', cls: 'text-muted' },
}

function AiOpinion({ incident: i }: { incident: Incident }) {
  const a = i.analysis
  if (!a) {
    return <p className="text-xs text-muted">{isMock ? 'Pas d’analyse IA en mode démo.' : i.hasVideo ? '⏳ Analyse IA en attente (le service IA doit être lancé).' : 'Analyse IA après réception de la vidéo.'} Vous pouvez prendre l'incident en charge sans attendre.</p>
  }
  if (a.status === 'echec') return <p className="text-sm text-muted">⊘ Analyse IA impossible pour cette vidéo : jugez sur la vidéo.</p>
  const other = aiDetected(i).filter((k) => k !== i.declaredType)
  return (
    <div className="rounded-lg border border-line p-2.5 text-sm">
      <p className="font-bold">Avis de l'IA <span className="text-xs font-normal text-muted">{a.tookS != null && `· ${Math.round(a.tookS)} s de calcul`}</span></p>
      <ul className="mt-1 space-y-1">
        {a.results.map((r) => (
          <li key={r.kind}>
            <span className={LEVEL[r.level].cls}><span aria-hidden="true">{LEVEL[r.level].icon} </span>{TYPE_LABEL[r.kind]} : {LEVEL[r.level].text}</span>
            <span className="block text-xs text-muted">{r.detail}</span>
          </li>
        ))}
      </ul>
      {other.length > 0 && <p className="mt-1 font-semibold text-warn">L'IA voit « {other.map((k) => TYPE_LABEL[k]).join(', ')} », différent du type déclaré.</p>}
      <p className="mt-1 text-xs text-muted">Aide à la décision, non évaluée sur des vidéos de témoins. « Non détecté » ne veut pas dire qu'il ne se passe rien.</p>
    </div>
  )
}

export function WitnessReport({ incident: i, admin }: { incident: Incident; admin: User }) {
  const [url, setUrl] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const others = WITNESS_TYPES.filter((t) => t !== i.declaredType)
  const [correction, setCorrection] = useState<WitnessType | ''>('')

  useEffect(() => () => { if (url) URL.revokeObjectURL(url) }, [url])

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      setUrl(URL.createObjectURL(await reportsApi.loadVideo(i.id, admin)))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Vidéo indisponible.')
    } finally {
      setLoading(false)
    }
  }

  const decide = async (verdict: Verdict, type?: WitnessType) => {
    setError(null)
    try {
      await reportsApi.review(i.id, verdict, type, admin)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Décision non enregistrée.')
    }
  }

  return (
    <section aria-labelledby="temoin" className="mb-3 space-y-3 rounded-lg border border-brand-600/50 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 id="temoin" className="font-bold">Signalement témoin</h3>
        <p className="text-sm font-bold">{i.verdict ? VERDICT_TEXT[i.verdict] : '○ À vérifier'}</p>
      </div>
      <p className="text-sm">
        <span className="text-muted">Type déclaré : </span><strong>{i.declaredType ? TYPE_LABEL[i.declaredType] : '—'}</strong>
        {i.verdict === 'corrige' && <> · <span className="text-muted">retenu : </span><strong>{TYPE_LABEL[i.type]}</strong></>}
      </p>
      <AiOpinion incident={i} />

      {url ? (
        <video src={url} controls muted playsInline controlsList="nodownload" disablePictureInPicture className="max-h-80 w-full rounded-lg bg-black" onContextMenu={(e) => e.preventDefault()} />
      ) : i.hasVideo ? (
        <button className="btn w-full" onClick={() => void load()} disabled={loading}>{loading ? 'Chargement…' : '▶ Voir la vidéo (scène possiblement violente)'}</button>
      ) : (
        <p role="status" className="rounded-lg border border-dashed border-line p-3 text-sm">⏳ La vidéo n'est pas encore arrivée.</p>
      )}
      {i.videoExpiresAt && <p className="text-xs text-muted">Vidéo supprimée le {dateTime(i.videoExpiresAt)}.</p>}

      <div className="flex flex-wrap items-center gap-2">
        <button className="btn btn-primary" aria-pressed={i.verdict === 'confirme'} onClick={() => void decide('confirme')}>Confirmer</button>
        <button className="btn" aria-pressed={i.verdict === 'fausse_alerte'} onClick={() => void decide('fausse_alerte')}>Fausse alerte</button>
        <span className="flex items-center gap-1.5">
          <select aria-label="Type correct" className="select" value={correction} onChange={(e) => setCorrection(e.target.value as WitnessType)}>
            <option value="">Autre type…</option>
            {others.map((t) => <option key={t} value={t}>{TYPE_LABEL[t]}</option>)}
          </select>
          <button className="btn" disabled={!correction} onClick={() => { if (correction) void decide('corrige', correction) }}>Corriger</button>
        </span>
      </div>
      <p className="text-xs">
        {i.trainingConsent
          ? usableForTraining(i) ? '✓ Utilisable pour l’entraînement (accord du témoin et vérification faite).' : 'Accord d’entraînement donné : utilisable après votre vérification.'
          : 'Pas d’accord d’entraînement : la vidéo sert uniquement à traiter cette alerte.'}
      </p>
      {error && <p role="alert" className="text-sm font-semibold text-danger"><span aria-hidden="true">⚠ </span>{error}</p>}
    </section>
  )
}
