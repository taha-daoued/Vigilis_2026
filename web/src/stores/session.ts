import { create } from 'zustand'
import { writeFloor } from '../lib/header'
import { authApi } from '../services'
import type { Role, User } from '../services'
import { resetDataSync } from './data'

interface SessionState {
  user: User | null
  login: (email: string, password: string) => Promise<User>
  loginWithGoogle: () => Promise<User>
  loginAs: (role: Role) => Promise<User>
  logout: () => void
}

/** Rien de la session précédente ne doit rester : données chargées et limite de la flèche retour. */
function forgetSession(): void {
  resetDataSync()
  writeFloor(null)
}

export const useSession = create<SessionState>((set, get) => {
  const open = (user: User) => {
    if (get().user?.id !== user.id) forgetSession()
    set({ user })
    return user
  }
  return {
    user: authApi.current(),
    async login(email, password) {
      return open(await authApi.login(email, password))
    },
    async loginWithGoogle() {
      return open(await authApi.loginWithGoogle())
    },
    async loginAs(role) {
      return open(await authApi.loginAs(role))
    },
    logout() {
      authApi.logout()
      forgetSession()
      set({ user: null })
    },
  }
})
