// Sélecteur de rôle de la démo : change de compte sans déconnexion manuelle. Les gardes de rôles restent appliquées.
import { useNavigate } from 'react-router-dom'
import { isMock } from '../services'
import type { Role } from '../services'
import { useSession } from '../stores/session'
import { useUi } from '../stores/ui'

export function RoleSwitcher() {
  const { user, loginAs } = useSession()
  const navigate = useNavigate()
  if (!user || !isMock) return null // en mode connecté, le rôle vient du compte : pas de changement de vue
  const go = async (role: Role) => {
    if (role === user.role) return
    await loginAs(role)
    navigate(role === 'admin' ? '/admin' : '/app')
  }
  return (
    <div role="group" aria-label="Changer de vue (démo)" className="flex items-center gap-2 text-xs">
      <span className="text-muted">Vue démo</span>
      <span className="segmented">
      {(['admin', 'user'] as Role[]).map((r) => (
        <button key={r} aria-pressed={user.role === r} onClick={() => void go(r)} >
          {r === 'admin' ? 'Admin' : 'Utilisateur'}
        </button>
      ))}
      </span>
    </div>
  )
}

export function TourButton() {
  const openTour = useUi((s) => s.openTour)
  return <button className="btn btn-ghost btn-sm" onClick={openTour}>Visite guidée</button>
}
