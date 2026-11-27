// Sélecteur de rôle de la démo : change de compte sans déconnexion manuelle. Les gardes de rôles restent appliquées.
import { useNavigate } from 'react-router-dom'
import { isMock } from '../services'
import type { Role } from '../services'
import { useSession } from '../stores/session'
import { useUi } from '../stores/ui'
import { Icon } from './Icon'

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
      <span className="hidden text-muted min-[1800px]:inline">Vue démo</span>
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

export function TourButton({ compact = false }: { compact?: boolean }) {
  const openTour = useUi((s) => s.openTour)
  return <button className="btn btn-ghost btn-sm" onClick={openTour} title="Visite guidée" aria-label="Visite guidée">{compact ? <><Icon name="help" /><span className="hidden min-[1800px]:inline">Visite guidée</span></> : 'Visite guidée'}</button>
}
