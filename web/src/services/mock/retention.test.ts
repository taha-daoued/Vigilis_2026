import { describe, expect, it } from 'vitest'
import { seedState } from '../../lib/seeds'
import type { Incident } from '../types'
import { MAX_INCIDENTS, MAX_LOGS, applyRetention } from './retention'

const make = (n: number, patch: Partial<Incident> = {}): Incident => ({
  ...seedState().incidents[0],
  id: `i-${n}`,
  status: 'nouveau',
  createdAt: new Date(2026, 0, 1, 0, n).toISOString(),
  ...patch,
})

describe('rétention de la démo', () => {
  it('ne touche pas un état sous la limite', () => {
    const s = seedState()
    const before = s.incidents.length
    expect(applyRetention(s).incidents.length).toBe(before)
  })

  it('retire les clôturés avant les non clôturés, puis les plus anciens', () => {
    const s = seedState()
    s.incidents = [make(0), make(1, { status: 'cloture' }), ...Array.from({ length: MAX_INCIDENTS }, (_, k) => make(k + 2))]
    const ids = new Set(applyRetention(s).incidents.map((i) => i.id))
    expect(ids.size).toBe(MAX_INCIDENTS)
    expect(ids.has('i-1')).toBe(false) // clôturé : retiré en premier
    expect(ids.has('i-0')).toBe(false) // puis le plus ancien
    expect(ids.has(`i-${MAX_INCIDENTS + 1}`)).toBe(true)
  })

  it('ne supprime jamais un SOS non clôturé', () => {
    const s = seedState()
    s.incidents = [make(0, { type: 'sos' }), ...Array.from({ length: MAX_INCIDENTS + 5 }, (_, k) => make(k + 1))]
    expect(applyRetention(s).incidents.some((i) => i.id === 'i-0')).toBe(true)
  })

  it('limite le journal aux entrées les plus récentes', () => {
    const s = seedState()
    const entry = s.logs[0]
    s.logs = Array.from({ length: MAX_LOGS + 10 }, (_, k) => ({ ...entry, id: `l-${k}` }))
    expect(applyRetention(s).logs.length).toBe(MAX_LOGS)
    expect(s.logs[s.logs.length - 1].id).toBe(`l-${MAX_LOGS + 9}`)
  })
})
