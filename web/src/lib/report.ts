// Signalement témoin : limites et règles partagées (mêmes valeurs que backend/app/reports.py).
import type { Incident, WitnessType } from '../services/types'

export const MAX_SECONDS = 15
export const MAX_BYTES = 30 * 1024 * 1024
export const MAX_PER_HOUR = 3
export const RETENTION_MS = 7 * 86_400_000
export const WITNESS_TYPES: WitnessType[] = ['incendie', 'violence', 'chute', 'vol', 'autre']
export const MAX_NOTE = 200

/** Date du jour sur l'appareil, au format des champs « date » (AAAA-MM-JJ). */
export function today(now = new Date()): string {
  const two = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`
}

/** AAAA-MM-JJ affiché JJ/MM/AAAA. */
export const formatDay = (day: string): string => day.split('-').reverse().join('/')

/** Message d'erreur, ou null si la vidéo est acceptable. La durée peut être inconnue (certains WebM) : on ne bloque pas. */
export function checkVideo(file: { type: string; size: number }, seconds: number | null): string | null {
  if (!file.type.startsWith('video/')) return 'Ce fichier n’est pas une vidéo.'
  if (file.size > MAX_BYTES) return 'Vidéo trop lourde (30 Mo au maximum). Filmez plus court.'
  if (seconds !== null && Number.isFinite(seconds) && seconds > MAX_SECONDS + 0.9) return `Vidéo trop longue (${Math.round(seconds)} s) : 15 s au maximum.`
  return null
}

/** Types que l'IA dit avoir détectés (règle complète remplie), pas les simples indices. */
export const aiDetected = (i: Incident) => i.analysis?.results.filter((r) => r.level === 'detecte').map((r) => r.kind) ?? []

/** La vidéo peut-elle servir à l'entraînement ? Il faut l'accord du témoin ET la vérification d'un administrateur. */
export const usableForTraining = (i: Incident): boolean => i.source === 'temoin' && !!i.hasVideo && i.trainingConsent === true && !!i.verdict
