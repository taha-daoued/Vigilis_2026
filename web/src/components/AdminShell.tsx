import { useEffect, useRef } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { startSimulator } from '../lib/simulator'
import { incidentsApi, isMock } from '../services'
import { TYPE_LABEL } from '../lib/format'
import { onIncidentArrival, startDataSync, useData } from '../stores/data'
import { useSession } from '../stores/session'
import { useToasts } from '../stores/toasts'
import { useUi } from '../stores/ui'
import { greetingName } from '../lib/header'
import { BackButton } from './BackButton'
import { DemoBanner } from './DemoBanner'
import { ThemeToggle } from './ThemeToggle'
import { BrandMark, Icon, type IconName } from './Icon'
import { RoleSwitcher, TourButton } from './RoleSwitcher'
import { Toaster } from './Toaster'

/** Bip court (Web Audio). Le contexte audio n'est créé qu'après un clic de l'utilisateur. */
let audio: AudioContext | null = null
function unlockAudio(): void {
  try {
    audio ??= new AudioContext()
    void audio.resume()
  } catch {
    /* audio indisponible */
  }
}
function beep(): void {
  if (!audio) return
  const osc = audio.createOscillator()
  osc.frequency.value = 880
  osc.connect(audio.destination)
  osc.start()
  osc.stop(audio.currentTime + 0.18)
}

const links: { to: string; label: string; icon: IconName; end?: boolean }[] = [
  { to: '/admin', label: 'Centre de commande', icon: 'map', end: true },
  { to: '/admin/health', label: 'Santé', icon: 'pulse' },
  { to: '/admin/stats', label: 'Statistiques', icon: 'chart' },
  { to: '/admin/detection', label: 'Détection', icon: 'eye' },
  { to: '/admin/evaluation', label: 'Performance et conformité', icon: 'check' },
  { to: '/admin/audit', label: "Journal d'activité", icon: 'doc' },
]

function SoundToggle() {
  const { soundOn, setSound } = useUi()
  return (
    <button className="btn" aria-pressed={soundOn} onClick={() => { if (!soundOn) unlockAudio(); setSound(!soundOn) }}
      title="Son uniquement pour les SOS et les alertes de violence">
      <Icon name={soundOn ? 'volume' : 'mute'} /><span className="hidden min-[1800px]:inline">{soundOn ? 'Son activé' : 'Son muet'}</span>
    </button>
  )
}

export function AdminShell() {
  const { user, logout } = useSession()
  const navigate = useNavigate()
  const push = useToasts((s) => s.push)
  const { supervision, setSupervision, soundOn, simRunning, resetUi } = useUi()
  const soundRef = useRef(soundOn)
  useEffect(() => { soundRef.current = soundOn }, [soundOn])

  useEffect(() => {
    startDataSync()
    return onIncidentArrival((inc) => {
      push(`${inc.deferred ? 'Témoignage après coup' : 'Nouvel incident'} : ${TYPE_LABEL[inc.type]}`, inc.description)
      // Son réservé aux SOS et à la violence, et seulement si l'utilisateur l'a activé.
      if (soundRef.current && !inc.deferred && (inc.type === 'sos' || inc.type === 'violence' || inc.source === 'temoin')) beep()
    })
  }, [push])

  // Simulateur : un seul, dans le shell, arrêté proprement à la déconnexion
  useEffect(() => (isMock && simRunning ? startSimulator(() => useData.getState().cameras) : undefined), [simRunning])

  // Mode supervision : plein écran + texte agrandi ; Échap (sortie du plein écran) quitte le mode
  useEffect(() => {
    if (!supervision) return
    document.documentElement.style.fontSize = '125%'
    void document.documentElement.requestFullscreen?.().catch(() => undefined)
    const onChange = () => { if (!document.fullscreenElement) setSupervision(false) }
    document.addEventListener('fullscreenchange', onChange)
    return () => {
      document.removeEventListener('fullscreenchange', onChange)
      document.documentElement.style.fontSize = ''
      if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined)
    }
  }, [supervision, setSupervision])

  const reset = async () => {
    if (window.confirm('Réinitialiser la démo ? Incidents, pannes simulées, résolutions et préférences reviennent aux valeurs de départ.')) {
      await incidentsApi.reset(user ?? undefined)
      resetUi()
      push('Démo réinitialisée', 'Données de départ restaurées.')
    }
  }

  return (
    <div className="flex h-full flex-col bg-bg text-ink">
      <DemoBanner />
      {supervision ? (
        <div className="topbar flex items-center gap-3 px-4 py-2">
          <BrandMark /><span className="font-extrabold">Vigilis · Salle de supervision</span>
          <div className="ml-auto flex items-center gap-2">
            <SoundToggle />
            <button className="btn" onClick={() => setSupervision(false)}>Quitter le mode supervision</button>
          </div>
        </div>
      ) : (
        <header className="topbar flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-2 max-sm:gap-x-1 max-sm:px-3">
          <span className="flex min-w-0 items-center gap-2.5 text-lg font-extrabold tracking-tight max-sm:flex-1 max-sm:gap-1.5 max-sm:text-base"><BackButton /><BrandMark /><span className="min-w-0 truncate">Hello {greetingName(user)}</span><span className="rounded-md bg-surface-2 px-1.5 py-0.5 text-xs font-semibold uppercase tracking-wider text-muted max-sm:hidden">Admin</span></span>
          <nav aria-label="Navigation administrateur" className="flex flex-wrap gap-1 max-sm:order-3 max-sm:gap-0">
            {links.map((l) => (
              <NavLink key={l.to} to={l.to} end={l.end} title={l.label} aria-label={l.label} className={({ isActive }) => `btn !min-h-10 !rounded-full !px-3.5 !text-[.85rem] max-sm:!min-w-10 max-sm:!px-2 ${isActive ? 'btn-primary' : 'btn-ghost'}`}>
                {({ isActive }) => (<><Icon name={l.icon} size={16} /><span className={isActive ? 'hidden lg:inline' : 'hidden min-[1800px]:inline'}>{l.label}</span></>)}
              </NavLink>
            ))}
          </nav>
          {/* Sur téléphone : vue, thème et son sur la 1re rangée ; navigation, remise à zéro et déconnexion sur la 2e. */}
          <div className="ml-auto flex flex-wrap items-center gap-2 max-sm:contents">
            <RoleSwitcher />
            <span className="max-sm:hidden"><TourButton compact /></span>
            <span className="flex gap-1 max-sm:ml-auto"><ThemeToggle /><SoundToggle /></span>
            <span className="hidden max-sm:order-2 max-sm:block max-sm:basis-full" aria-hidden="true" />
            <button className="btn max-sm:!hidden" title="Mode supervision" aria-label="Mode supervision" onClick={() => { navigate('/admin'); setSupervision(true) }}><Icon name="expand" /><span className="hidden min-[1800px]:inline">Mode supervision</span></button>
            {isMock && <button className="btn btn-ghost max-sm:order-4 max-sm:ml-auto max-sm:!px-2" title="Réinitialiser la démo" aria-label="Réinitialiser la démo" onClick={reset}><Icon name="reset" /><span className="hidden min-[1800px]:inline">Réinitialiser la démo</span></button>}
            <button className={`btn btn-ghost max-sm:order-4 max-sm:!px-2 ${isMock ? '' : 'max-sm:ml-auto'}`} title="Déconnexion" aria-label="Déconnexion" onClick={() => { logout(); navigate('/', { replace: true }) }}><Icon name="logout" /><span className="hidden min-[1800px]:inline">Déconnexion</span></button>
          </div>
        </header>
      )}
      <main className="page-enter min-h-0 flex-1 overflow-auto"><Outlet /></main>
      <Toaster />
    </div>
  )
}
