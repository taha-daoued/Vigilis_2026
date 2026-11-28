// Notifications push (Firebase Cloud Messaging) pour les administrateurs, en mode connecté seulement.
import { deleteToken, getMessaging, getToken } from 'firebase/messaging'
import { pushState, type PushState } from '../../lib/pushState'
import { apiFetch, firebaseApp } from './client'

const TOKEN_KEY = 'vigilis.push.token'
const VAPID_KEY: string = import.meta.env.VITE_FIREBASE_VAPID_KEY ?? '' // clé publique « Web Push »

function storedToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

const hasPush = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window

export function currentPushState(): PushState {
  return pushState({
    hasKey: VAPID_KEY !== '',
    hasPush: hasPush(),
    ios: /iPhone|iPad|iPod/.test(navigator.userAgent),
    installed: window.matchMedia('(display-mode: standalone)').matches,
    permission: 'Notification' in window ? Notification.permission : 'default',
    registered: storedToken() !== null,
  })
}

/** Service worker réservé au push, dans sa propre zone (/push/) : il ne met rien en cache. */
async function pushWorker(): Promise<ServiceWorkerRegistration> {
  const registration = await navigator.serviceWorker.register('/push-sw.js', { scope: '/push/' })
  const worker = registration.installing ?? registration.waiting
  if (!registration.active && worker) {
    await new Promise<void>((resolve, reject) => {
      worker.addEventListener('statechange', () => {
        if (worker.state === 'activated') resolve()
        if (worker.state === 'redundant') reject(new Error('Service worker refusé.'))
      })
    })
  }
  return registration
}

export async function enablePush(): Promise<void> {
  // La demande d'autorisation doit venir directement du clic (obligatoire sur iPhone).
  if ((await Notification.requestPermission()) !== 'granted') throw new Error('Autorisation refusée.')
  const token = await getToken(getMessaging(firebaseApp()), { vapidKey: VAPID_KEY, serviceWorkerRegistration: await pushWorker() })
  if (!token) throw new Error("Impossible d'obtenir l'identifiant de l'appareil.")
  await apiFetch('/devices', { method: 'POST', body: { token } })
  localStorage.setItem(TOKEN_KEY, token)
}

/** Désactivation (et déconnexion) : l'appareil est retiré du serveur et son identifiant détruit. */
export async function disablePush(): Promise<void> {
  const token = storedToken()
  if (!token) return
  try {
    localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* ignoré */
  }
  // Chaque étape est tentée même si l'autre échoue : un identifiant détruit ne reçoit plus rien.
  await apiFetch('/devices', { method: 'DELETE', body: { token } }).catch(() => undefined)
  await deleteToken(getMessaging(firebaseApp())).catch(() => undefined)
}
