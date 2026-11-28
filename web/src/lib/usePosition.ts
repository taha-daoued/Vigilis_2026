// Position de l'utilisateur : GPS réel si le consentement est donné (règles dans ./position).
import { useEffect, useState } from 'react'
import { isMock } from '../services'
import type { LatLng } from '../services'
import { resolvePosition, type PositionState } from './position'

export function usePosition(consent: boolean | null): PositionState {
  const [real, setReal] = useState<LatLng | null>(null)
  const [failure, setFailure] = useState<string | null>(null)

  useEffect(() => {
    if (consent !== true || !('geolocation' in navigator)) return
    navigator.geolocation.getCurrentPosition(
      (p) => {
        setReal({ lat: p.coords.latitude, lng: p.coords.longitude })
        setFailure(null)
      },
      () => setFailure('Position refusée ou indisponible (HTTPS requis).'),
      { enableHighAccuracy: true, timeout: 8000 },
    )
  }, [consent])

  const noApi = typeof navigator !== 'undefined' && !('geolocation' in navigator)
  return resolvePosition(consent, real, isMock, failure ?? (noApi ? 'Géolocalisation indisponible sur cet appareil.' : null))
}
