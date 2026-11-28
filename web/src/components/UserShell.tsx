import { useEffect } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { startDataSync } from '../stores/data'
import { useSession } from '../stores/session'
import { useSosTracking } from '../lib/useSosTracking'
import { greetingName } from '../lib/header'
import { BackButton } from './BackButton'
import { DemoBanner } from './DemoBanner'
import { ThemeToggle } from './ThemeToggle'
import { BrandMark, Icon, type IconName } from './Icon'
import { RoleSwitcher, TourButton } from './RoleSwitcher'

const tabs: { to: string; label: string; icon: IconName; end?: boolean }[] = [
  { to: '/app', label: 'SOS', icon: 'alert', end: true },
  { to: '/app/alertes', label: 'Alertes', icon: 'list' },
  { to: '/app/carte', label: 'Carte', icon: 'map' },
  { to: '/app/confidentialite', label: 'Vie privée', icon: 'lock' },
  { to: '/app/contacts', label: 'Contacts', icon: 'users' },
]

export function UserShell() {
  const { user, logout } = useSession()
  const navigate = useNavigate()
  useEffect(() => { startDataSync() }, [])
  useSosTracking() // reste actif quel que soit l'onglet ouvert

  return (
    <div className="min-h-full bg-bg text-ink">
      <DemoBanner />
      <div className="mx-auto flex min-h-[calc(100%-1.75rem)] max-w-md flex-col px-4 pb-24">
        <header className="flex flex-wrap items-center gap-x-1 gap-y-2 py-3">
          <BackButton />
          <p className="mr-auto flex min-w-0 flex-1 items-center gap-2.5 font-bold"><BrandMark size={30} /><span className="truncate">Hello {greetingName(user)}</span></p>
          <TourButton compact />
          <ThemeToggle />
          <button className="btn btn-ghost" title="Déconnexion" aria-label="Déconnexion" onClick={() => { logout(); navigate('/', { replace: true }) }}><Icon name="logout" /></button>
          <div className="basis-full empty:hidden"><RoleSwitcher /></div>
        </header>
        <main className="page-enter flex-1"><Outlet /></main>
      </div>
      <nav aria-label="Navigation de l'application" className="bottombar pb-[env(safe-area-inset-bottom)]">
        <ul className="mx-auto flex max-w-md gap-1 p-1.5">
          {tabs.map((t) => (
            <li key={t.to} className="flex-1">
              <NavLink to={t.to} end={t.end} className={({ isActive }) => `flex min-h-14 flex-col items-center justify-center gap-0.5 rounded-xl px-1 text-center text-[.72rem] font-semibold transition-colors ${isActive ? 'bg-brand-600/12 text-brand-600' : 'text-muted hover:bg-surface-2'}`}>
                <Icon name={t.icon} size={20} />{t.label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}
