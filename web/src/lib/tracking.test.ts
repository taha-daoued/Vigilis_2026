import { describe, expect, it } from 'vitest'
import type { Incident, TrailPoint } from '../services/types'
import { offsetMeters } from './geo'
import { movement, shouldSend, sosToTrack } from './tracking'

const here = { lat: 34.74, lng: 10.76 }
const T = Date.UTC(2026, 10, 27, 12)
const point = (metres: number, seconds: number): TrailPoint => ({ ...offsetMeters(here, metres, 0), at: new Date(T + seconds * 1000).toISOString() })

describe('suivi en direct', () => {
  it('envoie au début, quand la personne bouge, et sinon un signe de vie toutes les 15 s', () => {
    const last = { position: here, atMs: T }
    expect(shouldSend(null, here, T)).toBe(true)
    expect(shouldSend(last, offsetMeters(here, 50, 0), T + 2000)).toBe(false)
    expect(shouldSend(last, offsetMeters(here, 50, 0), T + 5000)).toBe(true)
    expect(shouldSend(last, here, T + 10_000)).toBe(false)
    expect(shouldSend(last, here, T + 15_000)).toBe(true)
  })

  it('ne suit que son propre SOS, ouvert et récent', () => {
    const sos = (id: string, extra: Partial<Incident> = {}) =>
      ({ id, type: 'sos', userId: 'u1', status: 'nouveau', receivedAt: new Date(T).toISOString(), ...extra }) as Incident
    expect(sosToTrack([sos('a'), sos('b', { receivedAt: new Date(T + 1000).toISOString() })], 'u1', T + 2000)?.id).toBe('b')
    expect(sosToTrack([sos('a', { status: 'cloture' }), sos('b', { userId: 'u2' }), sos('c', { type: 'chute' })], 'u1', T)).toBeUndefined()
    expect(sosToTrack([sos('a')], 'u1', T + 3 * 3_600_000)).toBeUndefined()
  })

  it('distingue fixe, en mouvement et pas assez de données', () => {
    expect(movement(undefined)).toBe('inconnu')
    expect(movement([point(0, 0)])).toBe('inconnu')
    expect(movement([point(0, 0), point(8, 15), point(3, 30)])).toBe('fixe')
    expect(movement([point(0, 0), point(40, 15), point(90, 30)])).toBe('mouvement')
    expect(movement([point(0, 0), point(500, 200), point(502, 215), point(501, 230)])).toBe('fixe') // arrivé puis immobile
  })
})
