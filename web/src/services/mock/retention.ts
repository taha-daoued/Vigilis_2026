// Rétention de la démo : sans limite, le simulateur (1 incident toutes les 20 à 40 s) accumule des milliers
// d'incidents en quelques heures et l'interface devient lente. On garde les plus récents.
import type { DbState } from '../types'

export const MAX_INCIDENTS = 150
export const MAX_LOGS = 400

/** Supprime les incidents en trop : d'abord les clôturés les plus anciens, puis les plus anciens. Modifie l'état reçu. */
export function applyRetention(state: DbState): DbState {
  const excess = state.incidents.length - MAX_INCIDENTS
  if (excess > 0) {
    const removable = [...state.incidents].sort(
      (a, b) => Number(a.status !== 'cloture') - Number(b.status !== 'cloture') || a.createdAt.localeCompare(b.createdAt),
    )
    // un SOS non clôturé n'est jamais supprimé : c'est un appel à l'aide qui attend
    const drop = new Set(removable.filter((i) => !(i.type === 'sos' && i.status !== 'cloture')).slice(0, excess).map((i) => i.id))
    state.incidents = state.incidents.filter((i) => !drop.has(i.id))
  }
  if (state.logs.length > MAX_LOGS) state.logs = state.logs.slice(-MAX_LOGS)
  return state
}
