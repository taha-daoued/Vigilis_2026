// Store des données : lit la couche services et se met à jour à chaque notification (temps réel simulé).
import { create } from 'zustand'
import { incidentsApi, prefsApi } from '../services'
import type { Camera, Incident, PrivacyPrefs, SystemHealth } from '../services'
import { DEFAULT_PREFS } from '../lib/seeds'

interface DataState {
  incidents: Incident[]
  cameras: Camera[]
  health: SystemHealth | null
  prefs: Record<string, PrivacyPrefs>
  ready: boolean
}

const EMPTY: DataState = { incidents: [], cameras: [], health: null, prefs: {}, ready: false }
export const useData = create<DataState>(() => EMPTY)

/** Préférences d'un utilisateur (valeurs par défaut tant que rien n'est enregistré). */
export const selectPrefs = (userId: string | undefined) => (s: DataState): PrivacyPrefs => (userId && s.prefs[userId]) || DEFAULT_PREFS

type ArrivalListener = (incident: Incident) => void
const arrivalListeners = new Set<ArrivalListener>()
/** S'abonne aux nouveaux incidents (toast, bip...). Renvoie la fonction de désabonnement. */
export function onIncidentArrival(l: ArrivalListener): () => void {
  arrivalListeners.add(l)
  return () => arrivalListeners.delete(l)
}

let started = false
let session = 0 // augmente à chaque remise à zéro : une réponse de l'ancienne session est ignorée
let unsubscribe: (() => void) | undefined
async function refresh(): Promise<void> {
  const mine = session
  const [incidents, cameras, health, prefs] = await Promise.all([
    incidentsApi.list(),
    incidentsApi.listCameras(),
    incidentsApi.getHealth(),
    prefsApi.getAll(),
  ])
  if (mine !== session) return
  const known = new Set(useData.getState().incidents.map((i) => i.id))
  const wasReady = useData.getState().ready
  useData.setState({ incidents, cameras, health, prefs, ready: true })
  if (wasReady) incidents.filter((i) => !known.has(i.id)).forEach((i) => arrivalListeners.forEach((l) => l(i)))
}

/** Démarre une seule fois le chargement et l'abonnement aux changements. */
export function startDataSync(): void {
  if (started) return
  started = true
  void refresh()
  unsubscribe = incidentsApi.subscribe(() => void refresh())
}

/** Déconnexion ou changement de compte : arrête la synchronisation et oublie les données de la session. */
export function resetDataSync(): void {
  session += 1
  unsubscribe?.()
  unsubscribe = undefined
  started = false
  useData.setState(EMPTY)
}
