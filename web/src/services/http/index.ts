// Implémentation FastAPI + Firebase des contrats de ../api.ts (activée par VITE_DATA_MODE=http).
import { GoogleAuthProvider, signInWithEmailAndPassword, signInWithPopup, signOut } from 'firebase/auth'
import { authErrorMessage } from './authErrors'
import { disablePush } from './push'
import { DEFAULT_PREFS } from '../../lib/seeds'
import type { AuthApi, IncidentsApi, PrefsApi, ReportsApi, Services, SosApi } from '../api'
import type { Incident, LogPage, PrivacyPrefs, Role, SystemHealth, User } from '../types'
import { API_URL, apiBlob, apiFetch, firebaseAuth } from './client'
import { RealtimeClient } from './realtime'
import { wsUrl } from './urls'

const USER_KEY = 'vigilis.http.user'
const PREFS_KEY = 'vigilis.http.prefs'

function readJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key)
    return raw ? (JSON.parse(raw) as T) : fallback
  } catch {
    return fallback
  }
}
function writeJson(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    /* stockage indisponible : on continue sans */
  }
}

/**
 * Écrans abonnés. Administrateur : le serveur envoie un signal par WebSocket (services/http/realtime.ts) et l'écran relit l'API.
 * Repli : sans WebSocket (utilisateur simple, serveur coupé), on interroge l'API toutes les 2,5 s ; avec WebSocket ouvert, une
 * relecture toutes les 30 s suffit comme filet de sécurité.
 */
const listeners = new Set<() => void>()
let timer: ReturnType<typeof setInterval> | undefined
const notify = () => listeners.forEach((l) => l())
const POLL_FALLBACK_MS = 2500
const POLL_WITH_SOCKET_MS = 30000

let socketClient: RealtimeClient | undefined
function realtime(): RealtimeClient {
  socketClient ??= new RealtimeClient({
    url: wsUrl(API_URL, window.location.href),
    getToken: async () => {
      const a = firebaseAuth()
      await a.authStateReady()
      return a.currentUser?.getIdToken()
    },
    onSignal: notify,
    onState: () => applyPolling(), // l'état du WebSocket change la cadence de l'interrogation
  })
  return socketClient
}

function applyPolling() {
  if (timer) clearInterval(timer)
  timer = undefined
  if (!listeners.size) return
  timer = setInterval(notify, socketClient?.state === 'open' ? POLL_WITH_SOCKET_MS : POLL_FALLBACK_MS)
}

/** Après la connexion Firebase : le rôle vient du serveur (custom claim vérifié), jamais du navigateur. */
async function loadProfile(): Promise<User> {
  const me = await apiFetch<{ uid: string; email: string | null; role: Role }>('/me')
  const displayName = firebaseAuth().currentUser?.displayName ?? undefined
  const user: User = { id: me.uid, name: me.email ?? me.uid, email: me.email ?? '', role: me.role, displayName }
  writeJson(USER_KEY, user)
  return user
}

const auth: AuthApi = {
  async login(email, password) {
    try {
      await signInWithEmailAndPassword(firebaseAuth(), email, password)
    } catch (e) {
      throw new Error(authErrorMessage(e))
    }
    return loadProfile()
  },
  async loginWithGoogle() {
    try {
      // Fenêtre ouverte directement au clic (sinon le navigateur la bloque).
      await signInWithPopup(firebaseAuth(), new GoogleAuthProvider())
    } catch (e) {
      throw new Error(authErrorMessage(e))
    }
    return loadProfile()
  },
  async loginAs() {
    throw new Error('Non disponible en mode connecté : utilisez un vrai compte.')
  },
  logout() {
    socketClient?.stop() // plus de connexion temps réel pour un compte déconnecté
    try {
      localStorage.removeItem(USER_KEY)
    } catch {
      /* ignoré */
    }
    // L'appareil est retiré des notifications avant la fermeture de la session (3 s au plus si le serveur ne répond pas).
    const wait = new Promise<void>((resolve) => setTimeout(resolve, 3000))
    void Promise.race([disablePush(), wait]).finally(() => signOut(firebaseAuth()))
  },
  current: () => readJson<User | null>(USER_KEY, null),
  demoAccounts: () => [],
}

const incidents: IncidentsApi = {
  list: () => apiFetch<Incident[]>('/incidents'),
  async listCameras() {
    return [] // pas de caméra réelle tant que le service IA n'est pas branché
  },
  searchLogs: (query) => apiFetch<LogPage>('/logs/search', { method: 'POST', body: query }),
  async getHealth(): Promise<SystemHealth> {
    const server = await apiFetch<{ status: string; ai?: 'actif' | 'inactif' }>('/health').catch(() => null)
    const apiUp = server?.status === 'ok'
    // Temps réel : actif si le WebSocket est ouvert, sinon dégradé (l'interrogation périodique prend le relais).
    const realtimeState = socketClient?.state === 'open' ? 'actif' : 'degrade'
    return { aiService: server?.ai ?? 'inactif', api: apiUp ? 'actif' : 'inactif', realtime: realtimeState, lastLatencyMs: null }
  },
  async setStatus(id, status, _actor, resolution) {
    if (status === 'cloture' && !resolution) throw new Error('Résolution obligatoire à la clôture (confirmé ou fausse alerte).')
    const inc = await apiFetch<Incident>(`/incidents/${id}`, { method: 'PATCH', body: { status, resolution } })
    notify()
    return inc
  },
  async createDetected() {
    throw new Error('Les détections viennent du service IA, pas du navigateur.')
  },
  async simulateCameraOutage() {
    return null
  },
  async restoreCameras() {
    return 0
  },
  subscribe(listener) {
    listeners.add(listener)
    if (auth.current()?.role === 'admin') realtime().start() // sans effet s'il tourne déjà
    applyPolling()
    return () => {
      listeners.delete(listener)
      if (!listeners.size) {
        socketClient?.stop()
        applyPolling()
      }
    }
  },
  async reset() {
    /* sans objet : les données sont réelles */
  },
}

const sos: SosApi = {
  async setSituation(id, situation) {
    await apiFetch(`/sos/${id}`, { method: 'PATCH', body: { situation } })
    notify()
  },
  async updatePosition(id, position) {
    await apiFetch(`/sos/${id}/position`, { method: 'POST', body: { position } })
  },
  async send(user, position, positionSource) {
    const res = await apiFetch<{ id: string }>('/sos', { method: 'POST', body: { position, positionSource: positionSource.slice(0, 40) } })
    notify()
    const now = new Date().toISOString()
    return {
      id: res.id,
      type: 'sos',
      status: 'nouveau',
      createdAt: now,
      receivedAt: now,
      position,
      source: 'app',
      userId: user.id,
      imageUrl: 'svg:sos:0',
      description: '',
      windowsConfirmed: 0,
    }
  },
}

const prefs: PrefsApi = {
  // Préférences gardées dans ce navigateur (pas encore côté serveur).
  async getAll() {
    return readJson<Record<string, PrivacyPrefs>>(PREFS_KEY, {})
  },
  async update(userId, patch) {
    const all = readJson<Record<string, PrivacyPrefs>>(PREFS_KEY, {})
    all[userId] = { ...DEFAULT_PREFS, ...all[userId], ...patch }
    writeJson(PREFS_KEY, all)
    notify()
  },
}

const reports: ReportsApi = {
  async create(input) {
    const res = await apiFetch<{ id: string }>('/reports', { method: 'POST', body: input })
    notify()
    return res.id
  },
  async uploadVideo(id, video) {
    await apiBlob(`/reports/${id}/video`, { method: 'PUT', body: video })
    notify()
  },
  async loadVideo(id) {
    return (await apiBlob(`/reports/${id}/video`)).blob()
  },
  async review(id, verdict, type) {
    await apiFetch(`/reports/${id}/review`, { method: 'PATCH', body: { verdict, type } })
    notify()
  },
  async withdrawConsent(id) {
    await apiFetch(`/reports/${id}/consent`, { method: 'PATCH', body: { trainingConsent: false } })
    notify()
  },
}

export const httpServices: Services = { incidents, auth, sos, prefs, reports }
