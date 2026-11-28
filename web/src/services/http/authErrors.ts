// Traduit les codes d'erreur Firebase Auth en messages compréhensibles.
const MESSAGES: Record<string, string> = {
  'auth/invalid-credential': 'E-mail ou mot de passe incorrect.',
  'auth/invalid-email': 'Adresse e-mail invalide.',
  'auth/user-disabled': 'Ce compte est désactivé.',
  'auth/too-many-requests': 'Trop de tentatives. Réessayez plus tard.',
  'auth/network-request-failed': 'Réseau indisponible.',
  // Connexion Google
  'auth/popup-closed-by-user': 'Fenêtre Google fermée avant la fin de la connexion.',
  'auth/cancelled-popup-request': 'Fenêtre Google fermée avant la fin de la connexion.',
  'auth/popup-blocked': 'La fenêtre Google a été bloquée. Autorisez les fenêtres surgissantes, ou ouvrez le lien dans le navigateur.',
  'auth/unauthorized-domain': "Cette adresse n'est pas autorisée pour la connexion Google.",
  'auth/operation-not-allowed': "La connexion Google n'est pas activée sur ce projet.",
  'auth/account-exists-with-different-credential': 'Un compte existe déjà avec cet e-mail. Utilisez le mot de passe.',
  'auth/operation-not-supported-in-this-environment': 'Connexion Google impossible ici. Ouvrez le lien dans le navigateur.',
}

export function authErrorMessage(error: unknown): string {
  const code = (error as { code?: string } | null)?.code ?? ''
  return MESSAGES[code] ?? 'Connexion impossible.'
}
