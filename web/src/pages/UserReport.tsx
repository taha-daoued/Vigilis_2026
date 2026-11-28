// Signalement par un témoin : filmer 15 s au plus, indiquer la nature, choisir l'accord d'entraînement, publier.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Icon } from '../components/Icon'
import { TypeBadge } from '../components/badges'
import { checkVideo, WITNESS_TYPES } from '../lib/report'
import { usePosition } from '../lib/usePosition'
import { reportsApi } from '../services'
import type { WitnessType } from '../services'
import { selectPrefs, useData } from '../stores/data'
import { useSession } from '../stores/session'

export function UserReport() {
  const user = useSession((s) => s.user)!
  const prefs = useData(selectPrefs(user.id))
  const pos = usePosition(prefs.gpsConsent)
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)
  const [type, setType] = useState<WitnessType | null>(null)
  const [consent, setConsent] = useState(false) // jamais coché d'avance
  const [sending, setSending] = useState(false)
  const [reportId, setReportId] = useState<string | null>(null) // fiche déjà créée : on ne renvoie que la vidéo
  const [done, setDone] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview) }, [preview])

  const pick = (f: File | undefined) => {
    if (!f) return
    setFileError(checkVideo(f, null))
    setFile(f)
    setPreview(URL.createObjectURL(f))
  }

  const publish = async () => {
    if (!file || !type) return
    setSending(true)
    setError(null)
    let id = reportId
    try {
      if (!id) {
        // D'abord la fiche : l'équipe est prévenue sans attendre la fin de l'envoi de la vidéo.
        id = await reportsApi.create({ declaredType: type, position: pos.position, trainingConsent: consent }, user)
        setReportId(id)
      }
      await reportsApi.uploadVideo(id, file)
      setDone(true)
    } catch (e) {
      const why = e instanceof Error ? e.message : 'Envoi impossible.'
      setError(id ? `Le signalement est parti, mais pas la vidéo : ${why}` : why)
    } finally {
      setSending(false)
    }
  }

  if (done) {
    return (
      <section className="card space-y-3 p-4 text-center" aria-live="polite">
        <p className="text-3xl text-ok" aria-hidden="true">✓</p>
        <h1 className="text-xl font-extrabold">Signalement envoyé</h1>
        <p className="text-sm">L'équipe de supervision va regarder la vidéo et décider. Ce n'est pas un appel aux secours.</p>
        <Link className="btn btn-primary w-full" to="/app/alertes">Voir mes alertes</Link>
        <Link className="btn w-full" to="/app">Retour au SOS</Link>
      </section>
    )
  }

  const ready = !!file && !fileError && !!type && !sending

  return (
    <section aria-labelledby="signaler" className="space-y-4">
      <h1 id="signaler" className="text-2xl font-extrabold tracking-tight">Signaler un incident</h1>
      <p role="note" className="rounded-xl border border-danger/60 bg-danger/10 p-3 text-sm font-semibold">
        <span aria-hidden="true">⚠ </span>Ne vous mettez pas en danger pour filmer. Si vous êtes menacé, utilisez le <Link className="underline" to="/app">bouton SOS</Link> et appelez les secours.
      </p>

      <div className="card space-y-3 p-4">
        <h2 className="font-bold">1. La vidéo (15 s au maximum)</h2>
        <label className="btn w-full cursor-pointer">
          <Icon name="eye" />{file ? 'Refilmer ou changer' : 'Filmer ou choisir une vidéo'}
          <input type="file" accept="video/*" capture="environment" className="sr-only" onChange={(e) => { pick(e.target.files?.[0]); e.target.value = '' }} disabled={!!reportId} />
        </label>
        {preview && (
          <video src={preview} controls muted playsInline className="max-h-64 w-full rounded-lg bg-black"
            onLoadedMetadata={(e) => { if (file) setFileError(checkVideo(file, e.currentTarget.duration)) }} />
        )}
        {fileError && <p role="alert" className="text-sm font-semibold text-danger"><span aria-hidden="true">⚠ </span>{fileError}</p>}
      </div>

      <div className="card space-y-2 p-4">
        <h2 id="nature" className="font-bold">2. Que voyez-vous ?</h2>
        <div className="grid grid-cols-2 gap-2" role="group" aria-labelledby="nature">
          {WITNESS_TYPES.map((t) => (
            <button key={t} className={`btn !justify-start ${type === t ? 'btn-primary' : ''}`} aria-pressed={type === t} disabled={!!reportId} onClick={() => setType(t)}>
              <TypeBadge type={t} />{type === t && <span aria-hidden="true">✓</span>}
            </button>
          ))}
        </div>
      </div>

      <div className="card space-y-2 p-4">
        <h2 className="font-bold">3. Votre accord (facultatif)</h2>
        <label className="flex items-start gap-3 text-sm">
          <input type="checkbox" className="mt-1 size-5 shrink-0" checked={consent} disabled={!!reportId} onChange={(e) => setConsent(e.target.checked)} />
          <span>J'autorise l'usage de cette vidéo pour améliorer les modèles d'IA du projet, y compris sur un service de calcul externe. Je peux retirer cet accord dans « Alertes ».</span>
        </label>
        <p className="text-xs text-muted">Sans accord, la vidéo est supprimée après 7 jours. Elle n'est visible que par les administrateurs.</p>
        <p className="text-xs text-muted">{pos.position ? `Votre position sera jointe (${pos.source}).` : 'Aucune position ne sera jointe.'}</p>
      </div>

      {error && <p role="alert" className="text-sm font-semibold text-danger"><span aria-hidden="true">⚠ </span>{error}</p>}
      <button className="btn btn-primary w-full py-3 text-base" disabled={!ready} onClick={() => void publish()}>
        {sending ? 'Envoi en cours…' : reportId ? 'Renvoyer la vidéo' : 'Publier le signalement'}
      </button>
      {!ready && !sending && <p className="text-center text-xs text-muted">Ajoutez une vidéo et choisissez sa nature pour publier.</p>}
    </section>
  )
}
