import { useEffect, useState } from 'react'
import { KIND_LABEL, TYPE_LABEL, dateTime } from '../lib/format'
import { downloadCsv, toCsv } from '../lib/csv'
import { useLogs } from '../lib/useLogs'
import { useNowMinute } from '../lib/useNow'
import { incidentsApi } from '../services'
import type { AlertKind, IncidentType, LogQuery, LogRow } from '../services'

type Period = 'heure' | 'jour' | 'semaine' | 'tout'
const PERIOD_MS: Record<Period, number> = { heure: 3_600_000, jour: 86_400_000, semaine: 7 * 86_400_000, tout: Infinity }
const PAGE_SIZES = [25, 50, 100]
const sel = 'mt-0.5 block min-h-11 rounded-lg border border-line bg-surface px-2'

export function AdminAudit() {
  const [q, setQ] = useState('')
  const [needle, setNeedle] = useState('')
  const [actor, setActor] = useState('tous')
  const [kind, setKind] = useState<AlertKind | 'tous'>('tous')
  const [type, setType] = useState<IncidentType | 'tous'>('tous')
  const [period, setPeriod] = useState<Period>('tout')
  const [desc, setDesc] = useState(true)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(PAGE_SIZES[0])
  // Au-delà de la page 1, la liste est figée à la plus récente entrée vue : les nouvelles ne décalent pas les lignes en cours de lecture.
  const [anchor, setAnchor] = useState<string>()
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState<string | null>(null)
  const nowMinute = useNowMinute()

  // La recherche part 300 ms après la dernière frappe (une requête par mot, pas par lettre).
  useEffect(() => {
    const t = setTimeout(() => { setNeedle(q.trim()); setPage(1); setAnchor(undefined) }, 300)
    return () => clearTimeout(t)
  }, [q])

  const filters = {
    order: desc ? 'desc' : 'asc',
    actor: actor === 'tous' ? undefined : actor,
    kind: kind === 'tous' ? undefined : kind,
    incidentType: type === 'tous' ? undefined : type,
    since: period === 'tout' ? undefined : new Date(nowMinute - PERIOD_MS[period]).toISOString(),
    until: anchor,
    q: needle || undefined,
  } satisfies Partial<LogQuery>

  const { data, error } = useLogs({ ...filters, page, pageSize })
  const rows = data?.items ?? []
  const total = data?.total ?? 0
  const current = data?.page ?? page
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const actors = data?.actors ?? []

  /** Tout changement de filtre ramène à la première page. */
  const filter = <T,>(set: (v: T) => void) => (v: T) => { set(v); setPage(1); setAnchor(undefined) }
  const goTo = (p: number) => {
    if (p === 1) setAnchor(undefined)
    else if (current === 1 && desc) setAnchor(rows[0]?.at)
    setPage(p)
  }

  const exportCsv = async () => {
    setExporting(true)
    setExportError(null)
    try {
      const all: LogRow[] = []
      // même filtres que l'écran, lus par pages de 100 (la taille maximale acceptée par le serveur)
      for (let p = 1; ; p++) {
        const res = await incidentsApi.searchLogs({ ...filters, page: p, pageSize: 100 })
        all.push(...res.items)
        if (res.items.length === 0 || all.length >= res.total) break
      }
      downloadCsv(
        `vigilis-audit-${new Date().toISOString().slice(0, 10)}.csv`,
        toCsv(['Date', 'Acteur', "Type d'action", 'Action', "Type d'incident", 'Incident'], all.map((l) => [l.at, l.actor, KIND_LABEL[l.kind], l.action, l.incidentType ? TYPE_LABEL[l.incidentType] : '', l.incidentId ?? ''])),
      )
    } catch (e) {
      setExportError(e instanceof Error ? e.message : 'Export impossible.')
    } finally {
      setExporting(false)
    }
  }

  const first = total === 0 ? 0 : (current - 1) * pageSize + 1
  const last = Math.min(current * pageSize, total)

  return (
    <div className="p-4">
      <h1 className="text-2xl font-extrabold tracking-tight">Journal d'activité</h1>
      <p className="mt-1 text-sm text-muted">Qui a fait quoi : prise en charge, clôture, résolution, panne simulée, réinitialisation. Les entrées les plus récentes, affichées page par page.</p>
      <div className="mt-3 flex flex-wrap items-end gap-3">
        <label className="text-sm font-semibold">Recherche
          <input value={q} onChange={(e) => setQ(e.target.value)} maxLength={80} className={`${sel} w-52`} placeholder="action, acteur, incident…" />
        </label>
        <label className="text-sm font-semibold">Acteur
          <select value={actor} onChange={(e) => filter(setActor)(e.target.value)} className={sel}>
            <option value="tous">Tous</option>
            {actors.map((a) => <option key={a} value={a}>{a}</option>)}
          </select>
        </label>
        <label className="text-sm font-semibold">Type d'action
          <select value={kind} onChange={(e) => filter(setKind)(e.target.value as AlertKind | 'tous')} className={sel}>
            <option value="tous">Tous</option>
            {(Object.keys(KIND_LABEL) as AlertKind[]).map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}
          </select>
        </label>
        <label className="text-sm font-semibold">Type d'incident
          <select value={type} onChange={(e) => filter(setType)(e.target.value as IncidentType | 'tous')} className={sel}>
            <option value="tous">Tous</option>
            {(Object.keys(TYPE_LABEL) as IncidentType[]).map((t) => <option key={t} value={t}>{TYPE_LABEL[t]}</option>)}
          </select>
        </label>
        <label className="text-sm font-semibold">Période
          <select value={period} onChange={(e) => filter(setPeriod)(e.target.value as Period)} className={sel}>
            <option value="heure">Dernière heure</option>
            <option value="jour">24 dernières heures</option>
            <option value="semaine">7 derniers jours</option>
            <option value="tout">Tout</option>
          </select>
        </label>
        <button className="btn ml-auto" onClick={() => void exportCsv()} disabled={total === 0 || exporting}>{exporting ? 'Export en cours…' : `Exporter en CSV (${total})`}</button>
      </div>
      {(error || exportError) && <p role="alert" className="mt-3 text-sm font-semibold text-danger"><span aria-hidden="true">⚠</span> {error ?? exportError}</p>}
      <div className="card mt-4 overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-sm" aria-busy={!data}>
          <caption className="sr-only">Journal d'activité global, page {current} sur {pages}</caption>
          <thead className="bg-surface-2 text-xs uppercase text-muted">
            <tr>
              <th scope="col" className="p-3" aria-sort={desc ? 'descending' : 'ascending'}>
                <button className="font-bold uppercase" onClick={() => filter(setDesc)(!desc)}>Date {desc ? '▼' : '▲'}</button>
              </th>
              <th scope="col" className="p-3">Acteur</th><th scope="col" className="p-3">Type d'action</th><th scope="col" className="p-3">Action</th><th scope="col" className="p-3">Incident</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {!data && <tr><td colSpan={5} className="p-4 text-muted">Chargement du journal…</td></tr>}
            {data && rows.length === 0 && <tr><td colSpan={5} className="p-4 text-muted">Aucune entrée pour ces filtres.</td></tr>}
            {rows.map((l) => (
              <tr key={l.id}>
                <td className="whitespace-nowrap p-3 font-mono text-xs">{dateTime(l.at)}</td>
                <td className="p-3">{l.actor}</td>
                <td className="p-3">{KIND_LABEL[l.kind]}</td>
                <td className="p-3">{l.action}</td>
                <td className="p-3">{l.incidentType ? TYPE_LABEL[l.incidentType] : '—'} {l.incidentId && <span className="font-mono text-xs text-muted">{l.incidentId}</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <nav aria-label="Pages du journal" className="z-10 mt-2 sm:sticky sm:bottom-0flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-surface px-3 py-2 text-sm">
        <p aria-live="polite"><strong>{first}–{last}</strong> sur {total} entrées{anchor && <span className="text-muted"> · liste figée, revenez à la page 1 pour voir les nouvelles</span>}</p>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1.5">Lignes
            <select value={pageSize} onChange={(e) => filter(setPageSize)(Number(e.target.value))} className="min-h-11 rounded-lg border border-line bg-surface px-2">
              {PAGE_SIZES.map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </label>
          <button className="btn" onClick={() => goTo(1)} disabled={current <= 1} aria-label="Première page">«</button>
          <button className="btn" onClick={() => goTo(current - 1)} disabled={current <= 1}>‹ Précédent</button>
          <span className="font-semibold">Page {current} / {pages}</span>
          <button className="btn" onClick={() => goTo(current + 1)} disabled={current >= pages}>Suivant ›</button>
          <button className="btn" onClick={() => goTo(pages)} disabled={current >= pages} aria-label="Dernière page">»</button>
        </div>
      </nav>
    </div>
  )
}
