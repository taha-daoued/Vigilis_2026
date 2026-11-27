// Thème réellement affiché : le choix de l'utilisateur, sinon sombre pour la supervision et clair ailleurs.
import { useLocation } from 'react-router-dom'
import { useTheme, type Theme } from '../stores/theme'

export function useEffectiveTheme(): Theme {
  const choice = useTheme((s) => s.choice)
  const { pathname } = useLocation()
  return choice ?? (pathname.startsWith('/admin') ? 'dark' : 'light')
}
