/// <reference types="node" />
import { readFileSync } from 'node:fs'
import { describe, expect, it, vi } from 'vitest'
import { pushState, type PushEnv } from './pushState'

const env: PushEnv = { hasKey: true, hasPush: true, ios: false, installed: false, permission: 'default', registered: false }

describe('état des notifications', () => {
  it('« activées » seulement avec autorisation ET appareil enregistré', () => {
    expect(pushState(env)).toBe('off')
    expect(pushState({ ...env, permission: 'granted' })).toBe('off')
    expect(pushState({ ...env, permission: 'granted', registered: true })).toBe('on')
  })
  it('explique ce qui bloque', () => {
    expect(pushState({ ...env, hasKey: false })).toBe('missing-key')
    expect(pushState({ ...env, ios: true, hasPush: false })).toBe('ios-install')
    expect(pushState({ ...env, ios: true, installed: true })).toBe('off')
    expect(pushState({ ...env, hasPush: false })).toBe('unsupported')
    expect(pushState({ ...env, permission: 'denied', registered: true })).toBe('denied')
  })
})

describe('service worker push', () => {
  const load = () => {
    const handlers: Record<string, (event: unknown) => void> = {}
    const self = {
      addEventListener: (name: string, handler: (event: unknown) => void) => { handlers[name] = handler },
      skipWaiting: vi.fn(),
      registration: { showNotification: vi.fn() },
      clients: { openWindow: vi.fn() },
    }
    new Function('self', readFileSync('public/push-sw.js', 'utf8'))(self)
    return { handlers, self }
  }

  it('affiche le titre reçu, ou un message par défaut', () => {
    const { handlers, self } = load()
    handlers.push({ data: { json: () => ({ data: { title: 'Nouvel SOS' } }) }, waitUntil: () => undefined })
    handlers.push({ data: null, waitUntil: () => undefined })
    expect(self.registration.showNotification.mock.calls.map((c) => c[0])).toEqual(['Nouvel SOS', 'Vigilis'])
  })

  it("n'ouvre que le tableau de bord", () => {
    const { handlers, self } = load()
    const close = vi.fn()
    handlers.notificationclick({ notification: { close, data: { url: 'https://exemple.test' } }, waitUntil: () => undefined })
    expect(close).toHaveBeenCalled()
    expect(self.clients.openWindow).toHaveBeenCalledWith('/admin')
  })
})
