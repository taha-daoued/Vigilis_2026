import { describe, expect, it } from 'vitest'
import { greetingName, pageIndex, sessionFloor } from './header'

describe('greetingName', () => {
  it('préfère le nom du compte', () => {
    expect(greetingName({ name: 'a@b.com', displayName: 'Sami Test' })).toBe('Sami Test')
  })
  it("sans nom, garde le début de l'e-mail", () => {
    expect(greetingName({ name: 'user@user.com' })).toBe('user')
  })
  it('garde un nom simple et accepte une session absente', () => {
    expect(greetingName({ name: 'Amina Demo' })).toBe('Amina Demo')
    expect(greetingName(null)).toBe('')
  })
})

describe('flèche retour', () => {
  it("lit le numéro de page, 0 s'il manque", () => {
    expect(pageIndex({ idx: 3 })).toBe(3)
    expect(pageIndex(null)).toBe(0)
  })
  it('garde la première page de la session comme limite', () => {
    expect(sessionFloor({ userId: 'a', idx: 2 }, 'a', 5)).toEqual({ userId: 'a', idx: 2 })
    expect(sessionFloor(null, 'a', 4)).toEqual({ userId: 'a', idx: 4 })
  })
  it("ne revient jamais aux pages d'un autre compte", () => {
    expect(sessionFloor({ userId: 'a', idx: 1 }, 'b', 6)).toEqual({ userId: 'b', idx: 6 })
  })
})
