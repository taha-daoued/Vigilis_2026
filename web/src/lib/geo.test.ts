import { describe, expect, it } from 'vitest'
import type { Camera } from '../services/types'
import { DEMO_CENTER, offsetMeters, placeLabel } from './geo'

const cameras = [{ id: 'c1', name: 'Parking', position: DEMO_CENTER } as Camera]

describe('placeLabel', () => {
  it('nomme le lieu quand la caméra est proche', () => {
    expect(placeLabel(offsetMeters(DEMO_CENTER, 100, 0), cameras)).toContain('Près de « Parking »')
  })
  it('ne donne que les coordonnées quand la position est loin de toute caméra', () => {
    expect(placeLabel(offsetMeters(DEMO_CENTER, 5000, 0), cameras)).not.toContain('Parking')
  })
  it('signale une position absente', () => {
    expect(placeLabel(null, cameras)).toBe('Position non transmise')
  })
})
