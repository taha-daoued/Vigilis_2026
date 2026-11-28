// Quel état afficher pour les notifications de cet appareil ? Règle pure, testable.
export type PushState = 'missing-key' | 'ios-install' | 'unsupported' | 'denied' | 'on' | 'off'

export interface PushEnv {
  hasKey: boolean
  hasPush: boolean // service worker + PushManager + Notification
  ios: boolean
  installed: boolean // ouverte depuis l'écran d'accueil
  permission: string
  registered: boolean // cet appareil est enregistré sur le serveur
}

export function pushState(env: PushEnv): PushState {
  if (!env.hasKey) return 'missing-key'
  // iPhone : le push web n'existe que pour l'application ajoutée à l'écran d'accueil (iOS 16.4+).
  if (env.ios && !env.installed) return 'ios-install'
  if (!env.hasPush) return 'unsupported'
  if (env.permission === 'denied') return 'denied'
  return env.permission === 'granted' && env.registered ? 'on' : 'off'
}

export const PUSH_TEXT: Record<PushState, string> = {
  'missing-key': 'Notifications non configurées sur ce serveur.',
  'ios-install': "Sur iPhone : ajoutez Vigilis à l'écran d'accueil, puis ouvrez-la depuis son icône.",
  unsupported: 'Ce navigateur ne permet pas les notifications.',
  denied: 'Notifications bloquées : autorisez-les dans les réglages du navigateur ou du téléphone.',
  on: 'Notifications activées sur cet appareil.',
  off: 'Recevoir les nouvelles alertes, même application fermée.',
}
