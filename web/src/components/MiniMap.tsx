// Mini-carte non interactive : position d'un incident ou de l'utilisateur.
import { useEffect } from 'react'
import { MapContainer, Marker, Polyline, TileLayer, useMap } from 'react-leaflet'
import type { LatLng } from '../services'
import { markerIcon } from './mapIcons'
import type { IncidentType } from '../services'

/** La carte suit la position quand elle change (SOS en direct). */
function Follow({ position }: { position: LatLng }) {
  const map = useMap()
  useEffect(() => { map.setView([position.lat, position.lng], map.getZoom(), { animate: false }) }, [map, position.lat, position.lng])
  return null
}

export function MiniMap({ position, type, label, trail }: { position: LatLng; type: IncidentType; label: string; trail?: LatLng[] }) {
  return (
    <MapContainer
      center={[position.lat, position.lng]}
      zoom={16}
      className="vg-map h-40 w-full rounded-lg"
      zoomControl={false}
      dragging={false}
      scrollWheelZoom={false}
      doubleClickZoom={false}
      touchZoom={false}
      keyboard={false}
      aria-label={label}
    >
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a>' url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
      <Follow position={position} />
      {trail && <Polyline positions={trail.map((p): [number, number] => [p.lat, p.lng])} pathOptions={{ color: '#dc2626', weight: 4, dashArray: '6 6' }} interactive={false} />}
      <Marker position={[position.lat, position.lng]} icon={markerIcon(type, false, false)} interactive={false} />
    </MapContainer>
  )
}
