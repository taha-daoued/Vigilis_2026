// Suivi en direct pendant un SOS : règles pures (quand envoyer, quel SOS suivre, fixe ou en mouvement).
import type { Incident, LatLng, SosSituation, TrailPoint } from '../services/types'
import { distanceMeters } from './proximity'

export const SITUATION_LABEL: Record<SosSituation, string> = { braquage: 'Braquage', enlevement: 'Enlèvement', suivi: 'On me suit' }

export const SEND_EVERY_MS = 5000
const MIN_MOVE_M = 5
const HEARTBEAT_MS = 15_000
export const STALE_AFTER_MS = 30_000
export const TRACKING_MAX_MS = 2 * 3_600_000

export interface Sent {
  position: LatLng
  atMs: number
}

/** On envoie si la personne a bougé, sinon un signe de vie toutes les 15 s. */
export function shouldSend(last: Sent | null, next: LatLng, nowMs: number): boolean {
  if (!last) return true
  const elapsed = nowMs - last.atMs
  if (elapsed < SEND_EVERY_MS - 500) return false
  return elapsed >= HEARTBEAT_MS || distanceMeters(last.position, next) >= MIN_MOVE_M
}

/** Le SOS à suivre : le plus récent de l'utilisateur, non clôturé, envoyé depuis moins de 2 h. */
export function sosToTrack(incidents: Incident[], userId: string, nowMs: number): Incident | undefined {
  return incidents
    .filter((i) => i.type === 'sos' && i.userId === userId && i.status !== 'cloture' && nowMs - Date.parse(i.receivedAt) <= TRACKING_MAX_MS)
    .sort((a, b) => Date.parse(b.receivedAt) - Date.parse(a.receivedAt))[0]
}

/**
 * Indice pour l'administrateur, pas une preuve : sur la dernière minute, plus de 30 m d'écart = « en mouvement ».
 * Le GPS dérive en intérieur et un braquage peut se déplacer.
 */
export function movement(trail: TrailPoint[] | undefined): 'mouvement' | 'fixe' | 'inconnu' {
  if (!trail?.length) return 'inconnu'
  const last = trail[trail.length - 1]
  const recent = trail.filter((p) => Date.parse(last.at) - Date.parse(p.at) <= 60_000)
  if (recent.length < 2 || Date.parse(last.at) - Date.parse(recent[0].at) < 10_000) return 'inconnu'
  return recent.some((p) => distanceMeters(p, last) > 30) ? 'mouvement' : 'fixe'
}
