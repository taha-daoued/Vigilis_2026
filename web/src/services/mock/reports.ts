// Signalement témoin en mode démo : mêmes règles que le backend, tout reste dans le navigateur.
import { TYPE_LABEL } from '../../lib/format'
import { formatDay, MAX_PER_HOUR, RETENTION_MS } from '../../lib/report'
import type { ReportsApi } from '../api'
import type { AlertKind, AlertLog, Incident } from '../types'
import { db } from './db'
import { videoStore } from './videoStore'

const VERDICT_LABEL = { confirme: 'confirmé', corrige: 'type corrigé', fausse_alerte: 'fausse alerte' } as const
const uid = (p: string) => `${p}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`
const log = (incidentId: string, kind: AlertKind, action: string, actor: string): AlertLog => ({ id: uid('log'), incidentId, kind, action, actor, at: new Date().toISOString() })
const report = (list: Incident[], id: string) => list.find((i) => i.id === id && i.source === 'temoin')

export const mockReports: ReportsApi = {
  async create(input, user) {
    const hourAgo = Date.now() - 3_600_000
    const recent = db.get().incidents.filter((i) => i.source === 'temoin' && i.userId === user.id && Date.parse(i.receivedAt) >= hourAgo)
    if (recent.length >= MAX_PER_HOUR) throw new Error(`Limite de ${MAX_PER_HOUR} signalements par heure atteinte. En cas de danger, utilisez le SOS.`)
    const now = new Date().toISOString()
    const deferred = input.timing === 'differe'
    if (deferred && !input.incidentDate) throw new Error("Date de l'incident obligatoire pour un témoignage après coup.")
    const note = input.note?.trim()
    const inc: Incident = {
      id: uid('inc'), type: input.declaredType, status: 'nouveau', createdAt: now, receivedAt: now, position: deferred ? null : input.position,
      ...(deferred ? { deferred: true, incidentDate: input.incidentDate } : {}), ...(note ? { note } : {}),
      source: 'temoin', userId: user.id, imageUrl: `svg:${input.declaredType}:0`,
      description: deferred
        ? `Témoignage après coup : ${TYPE_LABEL[input.declaredType]}, incident daté du ${formatDay(input.incidentDate!)} (déclaré, non vérifié). Non urgent.`
        : `Signalement témoin : ${TYPE_LABEL[input.declaredType]} (déclaré, non vérifié).`,
      windowsConfirmed: 0, declaredType: input.declaredType, trainingConsent: input.trainingConsent, hasVideo: false,
    }
    db.update((d) => {
      d.incidents.push(inc)
      d.logs.push(log(inc.id, 'signalement', 'Signalement témoin reçu', user.name))
    })
    return inc.id
  },
  async uploadVideo(id, video) {
    await videoStore.put(id, video)
    db.update((d) => {
      const inc = report(d.incidents, id)
      if (!inc) return
      inc.hasVideo = true
      inc.videoExpiresAt = inc.trainingConsent ? undefined : new Date(Date.parse(inc.receivedAt) + RETENTION_MS).toISOString()
      const author = d.logs.find((l) => l.incidentId === id && l.kind === 'signalement')?.actor // nom noté à la réception
      d.logs.push(log(id, 'signalement', 'Vidéo reçue', author ?? 'témoin'))
    })
  },
  async loadVideo(id, admin) {
    const inc = report(db.get().incidents, id)
    if (inc?.videoExpiresAt && Date.parse(inc.videoExpiresAt) <= Date.now()) await videoStore.remove(id)
    const video = await videoStore.get(id)
    if (!inc || !video) throw new Error('Vidéo indisponible (pas encore reçue, ou supprimée après le délai de conservation)')
    db.update((d) => d.logs.push(log(id, 'video_consultee', 'Vidéo consultée', admin.name)))
    return video
  },
  async review(id, verdict, type, admin) {
    db.update((d) => {
      const inc = report(d.incidents, id)
      if (!inc) return
      if (verdict === 'corrige' && (!type || type === inc.declaredType)) throw new Error('Choisissez un type différent du type déclaré')
      const now = new Date().toISOString()
      inc.verdict = verdict
      inc.reviewedAt = now
      if (verdict === 'corrige') inc.type = type!
      if (verdict === 'confirme') inc.type = inc.declaredType!
      d.logs.push(log(id, 'verification', `Vérification : ${VERDICT_LABEL[verdict]}${verdict === 'corrige' ? ` (${TYPE_LABEL[type!]})` : ''}`, admin.name))
      if (verdict === 'fausse_alerte' && inc.status !== 'cloture') {
        Object.assign(inc, { status: 'cloture', resolution: 'fausse_alerte', closedAt: now, takenAt: inc.takenAt ?? now, assignedTo: inc.assignedTo ?? admin.name })
        d.logs.push(log(id, 'cloture', 'Clôturé', admin.name), log(id, 'resolution', 'Résolution : Fausse alerte', admin.name))
      }
    })
  },
  async withdrawConsent(id, user) {
    db.update((d) => {
      const inc = report(d.incidents, id)
      if (!inc || inc.userId !== user.id || !inc.trainingConsent) return
      inc.trainingConsent = false
      inc.videoExpiresAt = new Date(Date.parse(inc.receivedAt) + RETENTION_MS).toISOString()
      d.logs.push(log(id, 'consentement', 'Accord d’entraînement retiré', user.name))
    })
  },
}
