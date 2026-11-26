// Connexion WebSocket du tableau de bord administrateur : le serveur envoie un signal « changed », l'écran relit /incidents.
// Le jeton Firebase part dans le PREMIER message (jamais dans l'URL, qui serait écrite dans les journaux du serveur).
// Si la connexion tombe, on se reconnecte avec une attente croissante, et l'appelant retombe sur l'interrogation périodique.

export type RealtimeState = 'closed' | 'connecting' | 'open'

/** Le strict nécessaire d'un WebSocket (permet de le remplacer par un faux dans les tests). */
export interface SocketLike {
  onopen: ((ev?: unknown) => void) | null
  onmessage: ((ev: { data: unknown }) => void) | null
  onclose: ((ev: { code?: number }) => void) | null
  onerror: ((ev?: unknown) => void) | null
  send(data: string): void
  close(): void
}

export interface RealtimeOptions {
  url: string
  getToken: () => Promise<string | undefined>
  onSignal: () => void
  onState: (state: RealtimeState) => void
  createSocket?: (url: string) => SocketLike
}

export const RETRY_DELAYS_MS = [1000, 2000, 4000, 8000, 10000] // puis 10 s
export const REFUSED_DELAY_MS = 30000 // le serveur a refusé (jeton ou rôle) : inutile d'insister à toute vitesse
export const READY_TIMEOUT_MS = 8000

export class RealtimeClient {
  private socket: SocketLike | null = null
  private retryTimer: ReturnType<typeof setTimeout> | undefined
  private readyTimer: ReturnType<typeof setTimeout> | undefined
  private attempts = 0
  private running = false
  private current: RealtimeState = 'closed'

  private readonly opts: RealtimeOptions

  constructor(opts: RealtimeOptions) {
    this.opts = opts
  }

  get state(): RealtimeState {
    return this.current
  }

  start(): void {
    if (this.running) return
    this.running = true
    this.attempts = 0
    void this.connect()
  }

  stop(): void {
    this.running = false
    clearTimeout(this.retryTimer)
    clearTimeout(this.readyTimer)
    const s = this.socket
    this.socket = null
    if (s) {
      s.onclose = s.onmessage = s.onopen = s.onerror = null
      try {
        s.close()
      } catch {
        /* déjà fermé */
      }
    }
    this.setState('closed')
  }

  private setState(next: RealtimeState): void {
    if (next === this.current) return
    this.current = next
    this.opts.onState(next)
  }

  private async connect(): Promise<void> {
    if (!this.running) return
    this.setState('connecting')
    let token: string | undefined
    try {
      token = await this.opts.getToken()
    } catch {
      token = undefined
    }
    if (!this.running) return
    if (!token) return this.scheduleRetry(false)
    let socket: SocketLike
    try {
      socket = (this.opts.createSocket ?? ((u) => new WebSocket(u) as unknown as SocketLike))(this.opts.url)
    } catch {
      return this.scheduleRetry(false)
    }
    this.socket = socket
    socket.onopen = () => socket.send(JSON.stringify({ type: 'auth', token }))
    socket.onmessage = (ev) => {
      let type: unknown
      try {
        type = (JSON.parse(String(ev.data)) as { type?: unknown }).type
      } catch {
        return
      }
      if (type === 'ready') {
        clearTimeout(this.readyTimer)
        this.attempts = 0
        this.setState('open')
        this.opts.onSignal() // on a pu rater des changements pendant la coupure : relecture complète
      } else if (type === 'changed') {
        this.opts.onSignal()
      }
    }
    socket.onerror = () => undefined // onclose suit toujours : on traite là
    socket.onclose = (ev) => {
      clearTimeout(this.readyTimer)
      if (this.socket !== socket) return
      this.socket = null
      this.setState('closed')
      this.scheduleRetry(ev.code === 1008)
    }
    this.readyTimer = setTimeout(() => socket.close(), READY_TIMEOUT_MS) // pas de « ready » : on ferme, onclose relance
  }

  private scheduleRetry(refused: boolean): void {
    if (!this.running) return
    this.setState('closed')
    const delay = refused ? REFUSED_DELAY_MS : RETRY_DELAYS_MS[Math.min(this.attempts, RETRY_DELAYS_MS.length - 1)]
    this.attempts += 1
    clearTimeout(this.retryTimer)
    this.retryTimer = setTimeout(() => void this.connect(), delay)
  }
}
