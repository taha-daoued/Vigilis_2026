import type { IncidentType } from '../services/types'

export const TYPE_COLOR: Record<IncidentType, string> = {
  violence: '#e11d48',
  chute: '#bf8a00',
  sos: '#7c3aed',
  vol: '#0d9488',
  incendie: '#c2410c',
  autre: '#475569',
}

/** Forme propre à chaque type : triangle, carré, cercle, losange, pentagone (incendie). */
export const TYPE_SHAPE: Record<IncidentType, string> = {
  violence: '50,6 94,90 6,90',
  chute: '10,10 90,10 90,90 10,90',
  sos: '',
  vol: '50,4 96,50 50,96 4,50',
  incendie: '50,4 92,34 76,92 24,92 8,34', // pentagone
  autre: '28,8 72,8 96,50 72,92 28,92 4,50', // hexagone
}
export const TYPE_GLYPH: Record<IncidentType, string> = { violence: '!', chute: '↓', sos: 'S', vol: '?', incendie: 'F', autre: '…' }

