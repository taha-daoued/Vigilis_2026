// Filtres, tri et pages du journal en mode démo : mêmes règles que le serveur (backend/app/audit.py).
import type { AlertLog, Incident, LogPage, LogQuery } from '../services/types'
import { KIND_LABEL, TYPE_LABEL } from './format'

// clôture et résolution ont la même heure : la résolution vient après. L'identifiant rend l'ordre stable d'une page à l'autre.
const compare = (a: AlertLog, b: AlertLog) =>
  Date.parse(a.at) - Date.parse(b.at) || Number(a.kind === 'resolution') - Number(b.kind === 'resolution') || a.id.localeCompare(b.id)

export function queryLogs(logs: AlertLog[], incidents: Incident[], query: LogQuery): LogPage {
  const types = new Map(incidents.map((i) => [i.id, i.type]))
  const needle = (query.q ?? '').trim().toLowerCase()
  const since = query.since ? Date.parse(query.since) : -Infinity
  const until = query.until ? Date.parse(query.until) : Infinity
  const rows = logs.filter((l) => {
    const type = l.incidentId ? types.get(l.incidentId) : undefined
    const at = Date.parse(l.at)
    return (
      (!query.incidentId || l.incidentId === query.incidentId) &&
      (!query.actor || l.actor === query.actor) &&
      (!query.kind || l.kind === query.kind) &&
      (!query.incidentType || type === query.incidentType) &&
      at >= since && at <= until &&
      (!needle || `${l.action} ${l.actor} ${l.incidentId ?? ''} ${KIND_LABEL[l.kind]} ${type ? TYPE_LABEL[type] : ''}`.toLowerCase().includes(needle))
    )
  })
  rows.sort((a, b) => (query.order === 'asc' ? compare(a, b) : compare(b, a)))
  const total = rows.length
  const page = Math.min(query.page, Math.max(1, Math.ceil(total / query.pageSize)))
  const items = rows.slice((page - 1) * query.pageSize, page * query.pageSize)
    .map((l) => ({ ...l, incidentType: l.incidentId ? types.get(l.incidentId) : undefined }))
  return { items, total, page, pageSize: query.pageSize, actors: [...new Set(logs.map((l) => l.actor))].sort() }
}
