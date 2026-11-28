import { describe, expect, it } from 'vitest'
import type { Incident } from '../services/types'
import { sortByPriority } from './priority'
import { formatDay, today, WITNESS_TYPES } from './report'
import { meanTakeSeconds } from './stats'

const base = { score: undefined, source: 'temoin', receivedAt: '2026-11-28T10:00:00Z' }
const make = (id: string, extra: object) => ({ id, type: 'vol', status: 'nouveau', ...base, ...extra }) as unknown as Incident

describe('témoignage après coup', () => {
  it('passe après toutes les urgences ouvertes, avant les incidents clos', () => {
    const list = [make('differe', { deferred: true }), make('clos', { status: 'cloture' }), make('en_cours', { status: 'en_cours' }), make('direct', {})]
    expect(sortByPriority(list).map((i) => i.id)).toEqual(['direct', 'en_cours', 'differe', 'clos'])
  })
  it("ne compte pas dans le délai moyen de prise en charge", () => {
    const taken = { takenAt: '2026-11-28T10:01:00Z' }
    expect(meanTakeSeconds([make('a', taken), make('b', { deferred: true, takenAt: '2026-11-28T18:00:00Z' })])).toBe(60)
  })
  it('formate les dates et propose le vol', () => {
    expect(today(new Date(2026, 0, 5))).toBe('2026-01-05')
    expect(formatDay('2026-11-12')).toBe('12/11/2026')
    expect(WITNESS_TYPES).toContain('vol')
  })
})
