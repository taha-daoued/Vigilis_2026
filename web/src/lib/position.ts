// Quelle position envoyer ? Règle pure. La position simulée n'existe QU'EN mode démo : en mode connecté,
// une fausse position enverrait les secours au mauvais endroit.
import type { LatLng } from '../services/types'
import { DEMO_CENTER } from './geo'

export const SIM_SOURCE = 'simulée (centre de la démo)'

export interface PositionState {
  /** Position utilisable pour un SOS ; null : le SOS part « sans position ». */
  position: LatLng | null
  /** Position affichable sur la carte (centre de la démo faute de mieux). */
  displayPosition: LatLng
  source: string
  message: string | null
}

/** Pastille d'état du SOS : « active » seulement si une position partira vraiment, pas dès que le partage est autorisé. */
export function positionPill(consent: boolean | null, position: LatLng | null): { ok: boolean; label: string } {
  if (consent !== true) return { ok: false, label: 'Position non partagée' }
  return position ? { ok: true, label: 'Position active' } : { ok: false, label: 'Position indisponible' }
}

export function resolvePosition(consent: boolean | null, real: LatLng | null, demo: boolean, failure: string | null): PositionState {
  if (consent === false) {
    return { position: null, displayPosition: DEMO_CENTER, source: 'non partagée', message: 'Partage GPS désactivé : le SOS sera envoyé sans position.' }
  }
  if (real) return { position: real, displayPosition: real, source: 'GPS réel (appareil)', message: null }
  if (demo) {
    return { position: DEMO_CENTER, displayPosition: DEMO_CENTER, source: SIM_SOURCE, message: failure ? `${failure} La position simulée de la démo est utilisée.` : null }
  }
  return {
    position: null,
    displayPosition: DEMO_CENTER,
    source: 'indisponible',
    // tant que le consentement n'est pas donné, rien n'a échoué : la carte de consentement suffit
    message: consent === true ? `${failure ?? 'Position en cours de recherche.'} Pour l'instant, le SOS partirait sans position.` : null,
  }
}
