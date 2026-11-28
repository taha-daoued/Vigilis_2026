// État du suivi en direct, affiché à l'utilisateur : il doit toujours savoir si sa position part.
import { create } from 'zustand'

interface TrackingState {
  /** SOS suivi en ce moment, ou null. */
  sosId: string | null
  lastSentAt: number | null
  /** Raison pour laquelle la position ne part pas. */
  problem: string | null
}

export const useTracking = create<TrackingState>(() => ({ sosId: null, lastSentAt: null, problem: null }))
