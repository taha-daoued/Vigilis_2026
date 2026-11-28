import { describe, expect, it } from 'vitest'
import type { Incident } from '../services/types'
import { comparePriority } from './priority'
import { aiDetected, checkVideo, MAX_BYTES, usableForTraining } from './report'

const video = { type: 'video/mp4', size: 1000 }

describe('signalement témoin', () => {
  it('accepte une courte vidéo et refuse le reste', () => {
    expect(checkVideo(video, 10)).toBeNull()
    expect(checkVideo(video, 15.4)).toBeNull()
    expect(checkVideo(video, Infinity)).toBeNull()
    expect(checkVideo(video, null)).toBeNull()
    expect(checkVideo(video, 22)).toContain('trop longue')
    expect(checkVideo({ type: 'video/mp4', size: MAX_BYTES + 1 }, 5)).toContain('trop lourde')
    expect(checkVideo({ type: 'image/png', size: 10 }, null)).toContain('pas une vidéo')
  })

  it('une vidéo ne sert à l’entraînement qu’avec accord et vérification', () => {
    const base = { source: 'temoin', hasVideo: true, trainingConsent: true, verdict: 'confirme' } as Incident
    expect(usableForTraining(base)).toBe(true)
    expect(usableForTraining({ ...base, trainingConsent: false })).toBe(false)
    expect(usableForTraining({ ...base, verdict: undefined })).toBe(false)
    expect(usableForTraining({ ...base, hasVideo: false })).toBe(false)
  })

  it('ne retient de l’IA que les détections complètes', () => {
    const analysis = { status: 'terminee', at: '', results: [{ kind: 'incendie', level: 'detecte', detail: '' }, { kind: 'violence', level: 'indice', detail: '' }] }
    expect(aiDetected({ analysis } as unknown as Incident)).toEqual(['incendie'])
    expect(aiDetected({} as Incident)).toEqual([])
  })

  it('un signalement à vérifier passe après les SOS et avant les détections', () => {
    const at = '2026-11-27T12:00:00Z'
    const mk = (extra: Partial<Incident>) => ({ status: 'nouveau', receivedAt: at, type: 'violence', source: 'camera', ...extra }) as Incident
    const sos = mk({ type: 'sos', source: 'app' })
    const witness = mk({ source: 'temoin', type: 'incendie' })
    const camera = mk({ score: 0.99 })
    const checked = mk({ source: 'temoin', verdict: 'confirme' })
    expect([checked, camera, witness, sos].sort(comparePriority)).toEqual([sos, witness, camera, checked])
  })
})
