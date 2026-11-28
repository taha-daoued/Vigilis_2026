import { describe, expect, it } from 'vitest'
import type { AlertLog, Incident } from '../services/types'
import { queryLogs } from './logQuery'

const log = (k: number, extra: Partial<AlertLog> = {}): AlertLog => ({
  id: `l-${String(k).padStart(3, '0')}`,
  incidentId: k % 2 ? 'c1' : 'v1',
  kind: 'detection',
  action: 'Incident détecté',
  actor: k % 2 ? 'Admin Démo' : 'Système',
  at: new Date(Date.UTC(2026, 10, 27, 12, k)).toISOString(),
  ...extra,
})
const logs = Array.from({ length: 60 }, (_, k) => log(k))
const incidents = [{ id: 'v1', type: 'violence' }, { id: 'c1', type: 'chute' }] as Incident[]

describe('journal : pages et filtres (mode démo)', () => {
  it('découpe en pages sans perte ni doublon, les plus récentes d\'abord', () => {
    const pages = [1, 2, 3].map((page) => queryLogs(logs, incidents, { page, pageSize: 25 }))
    expect(pages.map((p) => p.items.length)).toEqual([25, 25, 10])
    expect(pages[0].total).toBe(60)
    expect(pages[0].items[0].id).toBe('l-059')
    expect(new Set(pages.flatMap((p) => p.items.map((i) => i.id))).size).toBe(60)
    expect(queryLogs(logs, incidents, { page: 99, pageSize: 25 }).page).toBe(3)
  })

  it('filtre avant de paginer, et joint le type de l\'incident', () => {
    const r = queryLogs(logs, incidents, { page: 1, pageSize: 25, incidentType: 'chute' })
    expect(r.total).toBe(30)
    expect(r.items.every((i) => i.incidentType === 'chute')).toBe(true)
    expect(queryLogs(logs, incidents, { page: 1, pageSize: 25, q: 'VIOLENCE' }).total).toBe(30)
    expect(queryLogs(logs, incidents, { page: 1, pageSize: 25, actor: 'Admin Démo' }).total).toBe(30)
    expect(queryLogs(logs, incidents, { page: 1, pageSize: 25, until: logs[9].at }).total).toBe(10)
    expect(queryLogs(logs, incidents, { page: 1, pageSize: 25, since: logs[50].at }).total).toBe(10)
  })

  it('range la résolution après la clôture de la même seconde', () => {
    const both = [log(1, { id: 'a', kind: 'resolution' }), log(1, { id: 'b', kind: 'cloture' })]
    expect(queryLogs(both, [], { page: 1, pageSize: 10, order: 'asc' }).items.map((i) => i.kind)).toEqual(['cloture', 'resolution'])
  })
})
