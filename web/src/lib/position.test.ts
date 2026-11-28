import { describe, expect, it } from 'vitest'
import { DEMO_CENTER } from './geo'
import { positionPill, resolvePosition } from './position'

const real = { lat: 36.8, lng: 10.18 }

describe("pastille de position de l'écran SOS", () => {
  it('ne dit « active » que si une position partira avec le SOS', () => {
    expect(positionPill(true, real)).toEqual({ ok: true, label: 'Position active' })
    expect(positionPill(true, null)).toEqual({ ok: false, label: 'Position indisponible' })
    expect(positionPill(false, real).label).toBe('Position non partagée')
    expect(positionPill(null, null).ok).toBe(false)
  })
})

describe('position envoyée avec le SOS', () => {
  it('envoie la position réelle quand elle existe, en démo comme en connecté', () => {
    expect(resolvePosition(true, real, false, null).position).toEqual(real)
    expect(resolvePosition(true, real, true, null).position).toEqual(real)
  })

  it('en mode connecté, ne remplace JAMAIS un GPS absent par la position simulée', () => {
    const r = resolvePosition(true, null, false, 'Position refusée ou indisponible.')
    expect(r.position).toBeNull()
    expect(r.message).toContain('sans position')
    expect(resolvePosition(null, null, false, null)).toMatchObject({ position: null, message: null })
  })

  it('en mode démo, garde la position simulée et le dit', () => {
    const r = resolvePosition(true, null, true, 'Position refusée.')
    expect(r.position).toEqual(DEMO_CENTER)
    expect(r.source).toContain('simulée')
    expect(r.message).toContain('simulée')
  })

  it('sans consentement, aucune position, même réelle', () => {
    expect(resolvePosition(false, real, false, null).position).toBeNull()
    expect(resolvePosition(false, real, true, null).position).toBeNull()
  })
})
