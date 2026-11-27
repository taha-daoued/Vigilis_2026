// Bouton clair / sombre et application du thème sur <html>.
import { useLayoutEffect } from 'react'
import { useEffectiveTheme } from '../lib/useEffectiveTheme'
import { useTheme, type Theme } from '../stores/theme'
import { Icon } from './Icon'

/** Applique le thème sur <html> : un seul endroit, monté une fois dans l'application. */
export function ThemeSync() {
  const theme = useEffectiveTheme()
  useLayoutEffect(() => { // avant le premier affichage : pas d'éclair clair en mode sombre
    document.documentElement.dataset.theme = theme
    document.documentElement.style.colorScheme = theme // listes et barres de défilement natives assorties
  }, [theme])
  return null
}

export function ThemeToggle({ className = 'btn btn-ghost' }: { className?: string }) {
  const theme = useEffectiveTheme()
  const setChoice = useTheme((s) => s.setChoice)
  const next: Theme = theme === 'dark' ? 'light' : 'dark'
  const label = next === 'dark' ? 'Passer en mode sombre' : 'Passer en mode clair'
  return (
    <button className={className} onClick={() => setChoice(next)} title={label} aria-label={label}>
      <Icon name={next === 'dark' ? 'moon' : 'sun'} />
    </button>
  )
}
