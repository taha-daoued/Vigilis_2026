import type { Camera, LatLng } from '../services/types'
import { distanceMeters } from './proximity'

/** Centre de la démo : VITE_DEMO_CENTER="lat,lng" (par défaut Sfax, Tunisie). */
function parseCenter(raw: string | undefined): LatLng {
  const [lat, lng] = (raw ?? '').split(',').map((v) => Number(v.trim()))
  if (Number.isFinite(lat) && Number.isFinite(lng)) return { lat, lng }
  return { lat: 34.7406, lng: 10.7603 }
}

export const DEMO_CENTER: LatLng = parseCenter(import.meta.env.VITE_DEMO_CENTER)

/** Décale une position de (dx, dy) mètres vers l'est / le nord. */
export function offsetMeters(origin: LatLng, dx: number, dy: number): LatLng {
  const dLat = dy / 111_320
  const dLng = dx / (111_320 * Math.cos((origin.lat * Math.PI) / 180))
  return { lat: origin.lat + dLat, lng: origin.lng + dLng }
}

export function formatPosition(p: LatLng): string {
  return `${p.lat.toFixed(5)}, ${p.lng.toFixed(5)}`
}

/** Au-delà de cette distance, le nom d'une caméra ne décrit plus le lieu. */
export const NEAR_METERS = 300

/** Lieu lisible pour l'utilisateur : coordonnées arrondies, précédées de « Près de … » si une caméra est proche. */
export function placeLabel(p: LatLng | null, cameras: Camera[]): string {
  if (!p) return 'Position non transmise'
  const rounded = `${p.lat.toFixed(3)}, ${p.lng.toFixed(3)}`
  const nearest = [...cameras].sort((a, b) => distanceMeters(a.position, p) - distanceMeters(b.position, p))[0]
  return nearest && distanceMeters(nearest.position, p) <= NEAR_METERS ? `Près de « ${nearest.name} » · ${rounded}` : rounded
}
