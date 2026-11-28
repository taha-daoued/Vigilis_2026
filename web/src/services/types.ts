// Types partagés. Alignés sur le futur backend FastAPI (V2) : ne pas les changer sans mettre à jour le contrat.

export type IncidentType = 'violence' | 'chute' | 'sos' | 'vol' | 'incendie' | 'autre'
/** Nature qu'un témoin peut déclarer. */
export type WitnessType = 'incendie' | 'violence' | 'chute' | 'vol' | 'autre'
export type Verdict = 'confirme' | 'corrige' | 'fausse_alerte'
export type IncidentStatus = 'nouveau' | 'en_cours' | 'cloture'
export type Resolution = 'confirme' | 'fausse_alerte'
export type Role = 'user' | 'admin'

export interface LatLng {
  lat: number
  lng: number
}

export type SosSituation = 'braquage' | 'enlevement' | 'suivi'

export interface TrailPoint extends LatLng {
  at: string
}

export type AiLevel = 'detecte' | 'indice' | 'rien' | 'indisponible'

/** Avis du service IA sur la vidéo d'un témoin : une aide, jamais une décision. */
export interface AiAnalysis {
  status: 'terminee' | 'echec'
  results: { kind: 'incendie' | 'violence' | 'chute'; level: AiLevel; score?: number | null; detail: string }[]
  videoS?: number | null
  tookS?: number | null
  at: string
}

export interface Incident {
  id: string
  type: IncidentType
  /** Score 0-1 donné par le moteur de décision. Absent pour un SOS (pas d'IA). */
  score?: number
  status: IncidentStatus
  /** Moment de l'événement (détection ou envoi du SOS), ISO 8601. */
  createdAt: string
  /** Moment de réception par le système : sert au compteur d'attente. */
  receivedAt: string
  /** Prise en charge par un admin. */
  takenAt?: string
  closedAt?: string
  /** Renseignée à la clôture : confirmé ou fausse alerte. */
  resolution?: Resolution
  /** Null si l'utilisateur a révoqué son GPS : le SOS part « sans position ». */
  position: LatLng | null
  source: 'camera' | 'app' | 'temoin'
  cameraId?: string
  userId?: string
  /** Référence d'une vignette SVG générée (ex. "svg:violence:2"). Aucune vraie image en V1. */
  imageUrl: string
  description: string
  /** Nombre de fenêtres consécutives au-dessus du seuil au moment de l'alerte. */
  windowsConfirmed: number
  assignedTo?: string
  /** SOS : situation précisée par l'utilisateur après l'envoi. */
  situation?: SosSituation
  /** SOS suivi en direct : heure de la dernière position et trace récente. */
  positionAt?: string
  trail?: TrailPoint[]
  /** Signalement témoin : nature déclarée, accord d'entraînement, vidéo et décision de l'administrateur. */
  declaredType?: WitnessType
  /** Témoignage après coup (non urgent) : date déclarée de l'incident (AAAA-MM-JJ) et précision facultative. */
  deferred?: boolean
  incidentDate?: string
  note?: string
  trainingConsent?: boolean
  hasVideo?: boolean
  videoExpiresAt?: string
  verdict?: Verdict
  analysis?: AiAnalysis
  reviewedAt?: string
  /** Vrai pour la détection de vol (module expérimental). */
  experimental?: boolean
}

export type AlertKind =
  | 'detection'
  | 'sos'
  | 'prise_en_charge'
  | 'cloture'
  | 'resolution'
  | 'reouverture'
  | 'panne_camera'
  | 'retablissement'
  | 'reinitialisation'
  | 'situation'
  | 'signalement'
  | 'video_consultee'
  | 'verification'
  | 'consentement'
  | 'analyse_ia'

export interface AlertLog {
  id: string
  /** Null pour les événements système (panne simulée, réinitialisation). */
  incidentId: string | null
  kind: AlertKind
  action: string
  actor: string
  at: string // ISO 8601
}

export interface LogQuery {
  page: number
  pageSize: number
  order?: 'desc' | 'asc'
  actor?: string
  kind?: AlertKind
  incidentType?: IncidentType
  incidentId?: string
  since?: string
  until?: string
  q?: string
}

export type LogRow = AlertLog & { incidentType?: IncidentType | null }

/** Une page du journal : jamais la liste entière. */
export interface LogPage {
  items: LogRow[]
  total: number
  page: number
  pageSize: number
  /** Tous les acteurs consultables, pour le filtre. */
  actors: string[]
}

export interface Camera {
  id: string
  name: string
  position: LatLng
  online: boolean
  lastFrameAt: string
  /** Calculé à partir des incidents du jour. */
  incidentsToday: number
  /** Vrai si la caméra est hors ligne à cause de la panne simulée (« Rétablir » la remet en ligne). */
  simulatedOutage?: boolean
}

export type ServiceState = 'actif' | 'degrade' | 'inactif'

/** État du système : entièrement simulé en V1. */
export interface SystemHealth {
  aiService: ServiceState
  api: ServiceState
  realtime: ServiceState
  /** Latence de bout en bout du dernier incident (simulée). */
  lastLatencyMs: number | null
}

export interface PrivacyPrefs {
  /** Null tant que l'utilisateur n'a pas répondu. */
  gpsConsent: boolean | null
  shareCamerasOnMap: boolean
  /** Valeur indicative (simulée). */
  retentionDays: number
}

export interface User {
  id: string
  name: string
  email: string
  role: Role
  displayName?: string // nom du compte (Google), pour l'en-tête seulement
}

export interface DbState {
  incidents: Incident[]
  cameras: Camera[]
  logs: AlertLog[]
  health: SystemHealth
  prefs: Record<string, PrivacyPrefs>
}
