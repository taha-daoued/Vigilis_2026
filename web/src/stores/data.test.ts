import { describe, expect, it, vi } from 'vitest'

const off = vi.fn()
let answer: (list: unknown[]) => void = () => undefined
vi.mock('../services', () => ({
  incidentsApi: {
    list: () => new Promise((resolve) => { answer = resolve }),
    listCameras: async () => [],
    getHealth: async () => null,
    subscribe: () => off,
  },
  prefsApi: { getAll: async () => ({}) },
}))

import { resetDataSync, startDataSync, useData } from './data'

const tick = () => new Promise((r) => setTimeout(r, 0))

describe('déconnexion', () => {
  it('oublie les incidents et arrête la synchronisation', async () => {
    startDataSync()
    answer([{ id: 'a' }])
    await tick()
    expect(useData.getState().incidents).toHaveLength(1)
    resetDataSync()
    expect(off).toHaveBeenCalledOnce()
    expect(useData.getState()).toMatchObject({ incidents: [], ready: false })
  })

  it("ignore une réponse demandée avant la déconnexion", async () => {
    startDataSync()
    resetDataSync()
    answer([{ id: 'ancien' }])
    await tick()
    expect(useData.getState().incidents).toEqual([])
  })
})
