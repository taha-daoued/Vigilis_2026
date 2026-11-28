// Petites règles de l'en-tête (admin et utilisateur).
import type { User } from '../services/types'

/** Nom affiché après « Hello » : nom du compte (Google), sinon le début de l'e-mail. Jamais l'adresse complète. */
export function greetingName(user: Pick<User, 'name' | 'displayName'> | null | undefined): string {
  const name = user?.displayName?.trim() || user?.name?.trim() || ''
  return name.split('@')[0]
}

// Le navigateur garde son historique après une déconnexion. La flèche « retour » ne doit donc pas descendre
// sous la première page de la session en cours : le « plancher ».
export interface Floor {
  userId: string
  idx: number
}

/** Numéro de la page dans l'historique, donné par React Router. */
export function pageIndex(state: unknown): number {
  const idx = (state as { idx?: unknown } | null)?.idx
  return typeof idx === 'number' ? idx : 0
}

/** Garde le plancher du même compte ; autre compte, ou page plus ancienne : le plancher repart d'ici. */
export function sessionFloor(saved: Floor | null, userId: string, idx: number): Floor {
  return saved && saved.userId === userId && saved.idx <= idx ? saved : { userId, idx }
}

const FLOOR_KEY = 'vigilis.nav.floor'

export function readFloor(): Floor | null {
  try {
    const raw = sessionStorage.getItem(FLOOR_KEY)
    return raw ? (JSON.parse(raw) as Floor) : null
  } catch {
    return null
  }
}

export function writeFloor(floor: Floor | null): void {
  try {
    if (floor) sessionStorage.setItem(FLOOR_KEY, JSON.stringify(floor))
    else sessionStorage.removeItem(FLOOR_KEY)
  } catch {
    /* stockage indisponible : la flèche reste simplement grisée */
  }
}
