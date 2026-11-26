import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { READY_TIMEOUT_MS, REFUSED_DELAY_MS, RealtimeClient, RETRY_DELAYS_MS, type RealtimeState, type SocketLike } from './realtime'

class FakeSocket implements SocketLike {
  onopen: SocketLike['onopen'] = null
  onmessage: SocketLike['onmessage'] = null
  onclose: SocketLike['onclose'] = null
  onerror: SocketLike['onerror'] = null
  sent: string[] = []
  closed = false
  readonly url: string
  constructor(url: string) { this.url = url }
  send(data: string) { this.sent.push(data) }
  close() { this.closed = true }
  // aides de test : ce que ferait le réseau
  open() { this.onopen?.() }
  receive(msg: object | string) { this.onmessage?.({ data: typeof msg === 'string' ? msg : JSON.stringify(msg) }) }
  drop(code?: number) { this.onclose?.({ code }) }
}

function setup(token: string | undefined | (() => Promise<string | undefined>) = 'jeton-test') {
  const sockets: FakeSocket[] = []
  const states: RealtimeState[] = []
  const onSignal = vi.fn()
  const client = new RealtimeClient({
    url: 'ws://localhost:8000/ws',
    getToken: typeof token === 'function' ? token : async () => token,
    onSignal,
    onState: (s) => states.push(s),
    createSocket: (url) => { const s = new FakeSocket(url); sockets.push(s); return s },
  })
  return { client, sockets, states, onSignal }
}

const flush = () => vi.advanceTimersByTimeAsync(0)

beforeEach(() => { vi.useFakeTimers() })
afterEach(() => { vi.useRealTimers() })

describe('client WebSocket temps réel', () => {
  it("envoie le jeton dans le premier message, jamais dans l'URL", async () => {
    const { client, sockets } = setup()
    client.start()
    await flush()
    expect(sockets).toHaveLength(1)
    expect(sockets[0].url).toBe('ws://localhost:8000/ws')
    expect(sockets[0].url).not.toContain('jeton-test')
    sockets[0].open()
    expect(JSON.parse(sockets[0].sent[0])).toEqual({ type: 'auth', token: 'jeton-test' })
  })

  it('devient « open » seulement après le message ready, puis relit une fois', async () => {
    const { client, sockets, onSignal } = setup()
    client.start()
    await flush()
    sockets[0].open()
    expect(client.state).toBe('connecting')
    sockets[0].receive({ type: 'ready' })
    expect(client.state).toBe('open')
    expect(onSignal).toHaveBeenCalledTimes(1)
  })

  it('relance une relecture à chaque signal « changed » et ignore le reste', async () => {
    const { client, sockets, onSignal } = setup()
    client.start()
    await flush()
    sockets[0].receive({ type: 'ready' })
    onSignal.mockClear()
    sockets[0].receive({ type: 'changed' })
    sockets[0].receive({ type: 'changed' })
    sockets[0].receive({ type: 'inconnu' })
    sockets[0].receive('pas du json')
    expect(onSignal).toHaveBeenCalledTimes(2)
  })

  it('se reconnecte avec une attente croissante puis plafonnée', async () => {
    const { client, sockets } = setup()
    client.start()
    await flush()
    for (let i = 0; i < RETRY_DELAYS_MS.length + 1; i++) {
      const before = sockets.length
      sockets[before - 1].drop(1006)
      expect(client.state).toBe('closed')
      const delay = RETRY_DELAYS_MS[Math.min(i, RETRY_DELAYS_MS.length - 1)]
      await vi.advanceTimersByTimeAsync(delay - 1)
      expect(sockets).toHaveLength(before) // pas encore
      await vi.advanceTimersByTimeAsync(1)
      expect(sockets).toHaveLength(before + 1)
    }
  })

  it("repart de la première attente après une connexion réussie, et relit après la coupure", async () => {
    const { client, sockets, onSignal } = setup()
    client.start()
    await flush()
    sockets[0].drop(1006)
    await vi.advanceTimersByTimeAsync(RETRY_DELAYS_MS[0])
    sockets[1].drop(1006)
    await vi.advanceTimersByTimeAsync(RETRY_DELAYS_MS[1])
    sockets[2].receive({ type: 'ready' })
    expect(onSignal).toHaveBeenCalledTimes(1) // relecture : des changements ont pu arriver pendant la coupure
    sockets[2].drop(1006)
    await vi.advanceTimersByTimeAsync(RETRY_DELAYS_MS[0])
    expect(sockets).toHaveLength(4)
  })

  it("attend 30 s quand le serveur refuse (code 1008), au lieu d'insister", async () => {
    const { client, sockets } = setup()
    client.start()
    await flush()
    sockets[0].drop(1008)
    await vi.advanceTimersByTimeAsync(REFUSED_DELAY_MS - 1)
    expect(sockets).toHaveLength(1)
    await vi.advanceTimersByTimeAsync(1)
    expect(sockets).toHaveLength(2)
  })

  it('ferme et relance si le serveur ne répond pas ready à temps', async () => {
    const { client, sockets } = setup()
    client.start()
    await flush()
    sockets[0].open()
    await vi.advanceTimersByTimeAsync(READY_TIMEOUT_MS)
    expect(sockets[0].closed).toBe(true)
  })

  it('sans jeton (utilisateur déconnecté), ne crée aucun WebSocket et réessaie plus tard', async () => {
    const { client, sockets } = setup(async () => undefined)
    client.start()
    await flush()
    expect(sockets).toHaveLength(0)
    expect(client.state).toBe('closed')
    await vi.advanceTimersByTimeAsync(RETRY_DELAYS_MS[0])
    expect(sockets).toHaveLength(0) // toujours pas de jeton, et pas de plantage
  })

  it('stop ferme la connexion, annule les relances et ignore les messages tardifs', async () => {
    const { client, sockets, onSignal } = setup()
    client.start()
    await flush()
    sockets[0].receive({ type: 'ready' })
    onSignal.mockClear()
    client.stop()
    expect(sockets[0].closed).toBe(true)
    expect(client.state).toBe('closed')
    sockets[0].onmessage?.({ data: JSON.stringify({ type: 'changed' }) }) // retiré par stop
    await vi.advanceTimersByTimeAsync(60000)
    expect(sockets).toHaveLength(1)
    expect(onSignal).not.toHaveBeenCalled()
  })

  it('start deux fois ne crée pas deux connexions', async () => {
    const { client, sockets } = setup()
    client.start()
    client.start()
    await flush()
    expect(sockets).toHaveLength(1)
  })

  it("stop pendant l'obtention du jeton empêche toute connexion", async () => {
    let release!: (t: string) => void
    const { client, sockets } = setup(() => new Promise((r) => { release = r }))
    client.start()
    client.stop()
    release('jeton-test')
    await flush()
    expect(sockets).toHaveLength(0)
  })

  it("signale chaque changement d'état une seule fois", async () => {
    const { client, sockets, states } = setup()
    client.start()
    await flush()
    sockets[0].receive({ type: 'ready' })
    sockets[0].drop(1006)
    expect(states).toEqual(['connecting', 'open', 'closed'])
  })
})
