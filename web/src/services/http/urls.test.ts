import { describe, expect, it } from 'vitest'
import { wsUrl } from './urls'

describe('adresse du WebSocket', () => {
  it('suit une API absolue, comme en développement', () => {
    expect(wsUrl('http://localhost:8000', 'http://localhost:5173/admin')).toBe('ws://localhost:8000/ws')
  })

  it("se construit sur l'adresse de la page quand l'API est relative (tunnel)", () => {
    expect(wsUrl('/api', 'https://exemple.ngrok-free.app/admin')).toBe('wss://exemple.ngrok-free.app/api/ws')
    expect(wsUrl('/api/', 'http://127.0.0.1:4173/app')).toBe('ws://127.0.0.1:4173/api/ws')
  })
})
