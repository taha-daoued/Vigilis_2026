import { describe, expect, it } from 'vitest'
import { authErrorMessage } from './authErrors'

describe('messages de connexion', () => {
  it('traduit un mauvais mot de passe et un domaine non autorisé', () => {
    expect(authErrorMessage({ code: 'auth/invalid-credential' })).toBe('E-mail ou mot de passe incorrect.')
    expect(authErrorMessage({ code: 'auth/unauthorized-domain' })).toContain("n'est pas autorisée")
  })

  it('reste générique pour une erreur inconnue', () => {
    expect(authErrorMessage(new Error('x'))).toBe('Connexion impossible.')
    expect(authErrorMessage(null)).toBe('Connexion impossible.')
  })
})
