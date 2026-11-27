// Choix du thème, mémorisé dans le navigateur. null = thème par défaut de l'espace affiché.
import { create } from 'zustand'

export type Theme = 'light' | 'dark'
const KEY = 'vigilis.theme'

const read = (): Theme | null => {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'light' || v === 'dark' ? v : null
  } catch {
    return null
  }
}

export const useTheme = create<{ choice: Theme | null; setChoice: (t: Theme) => void }>((set) => ({
  choice: read(),
  setChoice(choice) {
    try {
      localStorage.setItem(KEY, choice)
    } catch {
      /* stockage indisponible : le choix vaut pour la session */
    }
    set({ choice })
  },
}))
