// File de priorité : SOS d'abord, puis score décroissant, puis ancienneté. Actions rapides sur chaque ligne.
import { memo, useMemo, useState } from 'react'
import { STATUS_LABEL, TYPE_LABEL, relativeTime } from '../lib/format'
import { comparePriority } from '../lib/priority'
import type { Incident, IncidentStatus, IncidentType } from '../services'
import { SITUATION_LABEL } from '../lib/tracking'
import { aiDetected, formatDay } from '../lib/report'
import { ResolutionBadge, StatusBadge, TypeBadge } from './badges'
import { Icon } from './Icon'
import { WaitCounter } from './WaitCounter'

type StatusFilter = IncidentStatus | 'actifs' | 'tous'
type Sort = 'priorite' | 'recent' | 'score'

interface Props {
  incidents: Incident[]
  selectedId: string | null
  freshIds: Set<string>
  waitThresholdS: number
  onThresholdChange: (s: number) => void
  onOpen: (id: string) => void
  onShowOnMap: (id: string) => void
  onTake: (incident: Incident) => void
  onRequestClose: (incident: Incident) => void
}

const sel = 'select w-full'
const PAGE = 50 // lignes affichées d'un coup : au-delà, le rendu devient lent

const Row = memo(function Row({ i, selected, fresh, thresholdS, onOpen, onShowOnMap, onTake, onRequestClose }: {
  i: Incident
  selected: boolean
  fresh: boolean
  thresholdS: number
} & Pick<Props, 'onOpen' | 'onShowOnMap' | 'onTake' | 'onRequestClose'>) {
  const mapTitle = i.position ? 'Voir sur la carte' : 'Position non transmise'
  return (
    <li className="row-item" data-selected={selected} data-status={i.status} data-fresh={fresh}>
      <button onClick={() => onOpen(i.id)} aria-current={selected} className="flex w-full flex-col gap-0.5 px-4 pt-2 text-left hover:bg-surface-2/60">
        <span className="flex items-center gap-2">
          <TypeBadge type={i.type} experimental={i.experimental} />
          <span className="truncate text-xs text-muted">
            {relativeTime(i.createdAt)} · {i.source === 'temoin' ? `${i.deferred && i.incidentDate ? `après coup · daté du ${formatDay(i.incidentDate)} · ` : ''}témoin · ${i.hasVideo ? 'vidéo' : 'sans vidéo'} · ${i.verdict ? 'vérifié' : 'à vérifier'}${aiDetected(i).length ? ` · IA : ${aiDetected(i).map((k) => TYPE_LABEL[k]).join(', ')}` : ''}` : i.score === undefined ? 'sans IA' : `score ${i.score.toFixed(2)}`}{!i.position && ' · sans position'}
          </span>
          <span className="ml-auto shrink-0"><StatusBadge status={i.status} /></span>
        </span>
        <span className="truncate text-sm">
          {i.situation && <strong className="mr-1.5 rounded bg-danger/15 px-1.5 py-0.5 text-xs text-danger"><span aria-hidden="true">⚠ </span>{SITUATION_LABEL[i.situation]}</strong>}
          {i.description}
        </span>
      </button>
      <div className="flex items-center gap-1.5 px-4 pb-2 pt-1">
        {i.status === 'nouveau' && !i.deferred && <WaitCounter receivedAt={i.receivedAt} thresholdS={thresholdS} compact />}
        {i.deferred && i.status !== 'cloture' && <span className="rounded border border-line bg-surface-2 px-1.5 py-0.5 text-xs font-semibold text-muted">Après coup · non urgent</span>}
        {i.status === 'cloture' && i.resolution && <ResolutionBadge resolution={i.resolution} />}
        <span className="ml-auto flex shrink-0 gap-1.5">
          {i.status === 'nouveau' && <button className="btn btn-primary btn-sm" onClick={() => onTake(i)}>Prendre en charge</button>}
          <button className="btn btn-sm !min-w-9 !px-2" disabled={!i.position} title={mapTitle} aria-label={mapTitle} onClick={() => onShowOnMap(i.id)}><Icon name="map" size={16} /></button>
          {i.status !== 'cloture' && <button className="btn btn-sm" onClick={() => onRequestClose(i)}>Clôturer…</button>}
        </span>
      </div>
    </li>
  )
})

export function PriorityQueue({ incidents, selectedId, freshIds, waitThresholdS, onThresholdChange, onOpen, onShowOnMap, onTake, onRequestClose }: Props) {
  const [type, setType] = useState<IncidentType | 'tous'>('tous')
  const [status, setStatus] = useState<StatusFilter>('actifs')
  const [sort, setSort] = useState<Sort>('priorite')

  const [limit, setLimit] = useState(PAGE)

  const rows = useMemo(() => {
    const filtered = incidents.filter(
      (i) => (type === 'tous' || i.type === type) && (status === 'tous' ? true : status === 'actifs' ? i.status !== 'cloture' : i.status === status),
    )
    const cmp: Record<Sort, (a: Incident, b: Incident) => number> = {
      priorite: comparePriority,
      recent: (a, b) => +new Date(b.createdAt) - +new Date(a.createdAt),
      score: (a, b) => (b.score ?? -1) - (a.score ?? -1),
    }
    return [...filtered].sort(cmp[sort])
  }, [incidents, type, status, sort])

  const newCount = rows.filter((i) => i.status === 'nouveau' && !i.deferred).length

  return (
    <section aria-label="File de priorité" className="flex h-full min-h-0 flex-col">
      <header className="space-y-2 border-b border-line bg-surface-2/40 px-3 py-2.5">
        <div className="flex items-baseline justify-between gap-2">
          <h2 className="text-base font-extrabold">Incidents <span className="rounded-full bg-brand-600 px-2 py-0.5 text-xs font-bold text-white">{rows.length}</span></h2>
          <p className="text-xs font-semibold text-muted">{newCount} à prendre en charge</p>
        </div>
        <div className="grid grid-cols-2 gap-2">
          <select aria-label="Filtrer par type" className={sel} value={type} onChange={(e) => setType(e.target.value as IncidentType | 'tous')}>
            <option value="tous">Tous les types</option>
            {(Object.keys(TYPE_LABEL) as IncidentType[]).map((t) => <option key={t} value={t}>{TYPE_LABEL[t]}</option>)}
          </select>
          <select aria-label="Filtrer par statut" className={sel} value={status} onChange={(e) => setStatus(e.target.value as StatusFilter)}>
            <option value="actifs">Ouverts</option>
            <option value="tous">Tous les statuts</option>
            {(Object.keys(STATUS_LABEL) as IncidentStatus[]).map((s) => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}
          </select>
          <select aria-label="Trier la liste" className={sel} value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
            <option value="priorite">Tri : priorité</option>
            <option value="recent">Tri : plus récent</option>
            <option value="score">Tri : score</option>
          </select>
          <select aria-label="Attente maximale avant alerte" className={sel} value={waitThresholdS} onChange={(e) => onThresholdChange(Number(e.target.value))}>
            <option value={60}>Attente 1 min</option>
            <option value={120}>Attente 2 min</option>
            <option value={300}>Attente 5 min</option>
          </select>
        </div>
      </header>
      <ul aria-live="polite" aria-relevant="additions" className="min-h-0 flex-1 divide-y divide-line overflow-auto">
        {rows.length === 0 && <li className="grid place-items-center gap-1 p-8 text-center text-sm text-muted"><span className="text-2xl" aria-hidden="true">✓</span>Aucun incident pour ces filtres.</li>}
        {rows.slice(0, limit).map((i) => (
          <Row key={i.id} i={i} selected={i.id === selectedId} fresh={freshIds.has(i.id)} thresholdS={waitThresholdS}
            onOpen={onOpen} onShowOnMap={onShowOnMap} onTake={onTake} onRequestClose={onRequestClose} />
        ))}
        {rows.length > limit && (
          <li className="p-3">
            <button className="btn w-full" onClick={() => setLimit(limit + PAGE)}>Afficher plus ({rows.length - limit} restants)</button>
          </li>
        )}
      </ul>
    </section>
  )
}
