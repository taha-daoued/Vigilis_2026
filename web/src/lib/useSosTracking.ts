// Tant qu'un SOS de l'utilisateur est ouvert : envoie sa position GPS réelle toutes les 5 s et garde l'écran allumé.
// Limite d'une application web : cela s'arrête si le téléphone est verrouillé ou l'application en arrière-plan.
import { useEffect } from 'react'
import { sosApi } from '../services'
import { selectPrefs, useData } from '../stores/data'
import { useSession } from '../stores/session'
import { useTracking } from '../stores/tracking'
import { useNowMinute } from './useNow'
import { SEND_EVERY_MS, shouldSend, sosToTrack, type Sent } from './tracking'

export function useSosTracking(): void {
  const userId = useSession((s) => s.user?.id)
  const consent = useData(selectPrefs(userId)).gpsConsent
  const now = useNowMinute()
  const sosId = useData((s) => (userId ? sosToTrack(s.incidents, userId, Math.max(now, Date.now()))?.id : undefined)) ?? null
  const active = sosId !== null && consent === true

  useEffect(() => {
    if (!active) {
      useTracking.setState({ sosId: null, lastSentAt: null, problem: sosId && consent !== true ? 'Partage GPS désactivé : votre position n’est pas envoyée.' : null })
      return
    }
    let stopped = false
    let last: Sent | null = null
    useTracking.setState({ sosId, lastSentAt: null, problem: null })
    const fail = (problem: string) => { if (!stopped) useTracking.setState({ problem }) }

    const tick = () => {
      if (!('geolocation' in navigator)) return fail('GPS indisponible sur cet appareil.')
      // Uniquement une vraie position récente : jamais la position simulée de la démo, jamais une ancienne.
      navigator.geolocation.getCurrentPosition(
        (p) => {
          if (stopped) return
          const position = { lat: p.coords.latitude, lng: p.coords.longitude }
          if (!shouldSend(last, position, Date.now())) return
          last = { position, atMs: Date.now() }
          sosApi.updatePosition(sosId!, position).then(
            () => { if (!stopped) useTracking.setState({ lastSentAt: Date.now(), problem: null }) },
            () => { last = null; fail('Envoi impossible : vérifiez votre connexion.') },
          )
        },
        () => fail('Position refusée ou introuvable (HTTPS requis).'),
        { enableHighAccuracy: true, maximumAge: 3000, timeout: SEND_EVERY_MS },
      )
    }
    tick()
    const timer = setInterval(tick, SEND_EVERY_MS)

    // Écran maintenu allumé quand le navigateur le permet ; à redemander après un retour au premier plan.
    let lock: { release: () => Promise<void> } | null = null
    const keepAwake = async () => {
      try {
        if (document.visibilityState === 'visible') lock = (await navigator.wakeLock?.request('screen')) ?? null
        if (stopped) void lock?.release()
      } catch {
        /* refusé (batterie faible...) : le suivi continue tant que l'écran reste allumé */
      }
    }
    void keepAwake()
    const onVisible = () => { void keepAwake(); if (document.visibilityState === 'visible') tick() }
    document.addEventListener('visibilitychange', onVisible)

    return () => {
      stopped = true
      clearInterval(timer)
      document.removeEventListener('visibilitychange', onVisible)
      void lock?.release()
    }
  }, [active, sosId, consent])
}
