import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { DemoBanner } from '../components/DemoBanner'
import { BrandMark, Icon, type IconName } from '../components/Icon'
import { ThemeToggle } from '../components/ThemeToggle'
import { TourButton } from '../components/RoleSwitcher'
import { tourAlreadySeen, useUi } from '../stores/ui'

const FLOW: { label: string; icon: IconName }[] = [
  { label: 'Caméra', icon: 'eye' },
  { label: 'Analyse IA (pose, vidéo, feu)', icon: 'pulse' },
  { label: 'Règle de décision', icon: 'check' },
  { label: 'Alerte', icon: 'alert' },
  { label: 'Carte admin', icon: 'map' },
]
const DETECTORS: { title: string; text: string; icon: IconName }[] = [
  { title: 'Chute', text: 'Pose du corps et règles temporelles : descente rapide puis immobilité.', icon: 'person' },
  { title: 'Violence', text: 'Modèle vidéo sur fenêtres de 5 s, confirmé sur deux fenêtres consécutives.', icon: 'alert' },
  { title: 'Incendie', text: 'Détecteur de flamme et de fumée avec règle de persistance.', icon: 'flame' },
  { title: 'SOS', text: 'Bouton à appui long avec position consentie, sans aucune IA.', icon: 'shield' },
]



export function Home() {
  const openTour = useUi((s) => s.openTour)
  // Visite guidée proposée à la première visite ; relançable ensuite avec le bouton.
  useEffect(() => { if (!tourAlreadySeen()) openTour() }, [openTour])
  return (
    <div className="hero-bg min-h-full text-ink">
      <DemoBanner />
      <main className="page-enter mx-auto max-w-5xl px-4 py-10 sm:py-14">
        <div className="flex items-center gap-3"><BrandMark size={44} /><span className="text-xl font-extrabold tracking-tight">Vigilis</span><span className="ml-auto"><ThemeToggle /></span></div>
        <h1 className="mt-8 max-w-3xl text-4xl font-extrabold leading-[1.1] tracking-tight sm:text-5xl">
          Détecter tôt, <span className="bg-gradient-to-r from-brand-500 to-[#7c3aed] bg-clip-text text-transparent">alerter vite.</span>
        </h1>
        <p className="mt-5 max-w-2xl text-lg text-muted">
          Vigilis signale en temps réel les situations à risque : chute, violence, incendie ou urgence médicale.
          Une caméra analysée par l'IA et un bouton SOS sur mobile alimentent une même carte de supervision.
          Le système détecte tôt et alerte vite ; il ne prédit pas.
        </p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link to="/login" state={{ role: 'user' }} className="btn btn-primary !px-5">Espace utilisateur</Link>
          <Link to="/login" state={{ role: 'admin' }} className="btn !px-5">Espace administrateur</Link>
          <TourButton />
        </div>

        <section aria-labelledby="modules" className="mt-12">
          <h2 id="modules" className="text-sm font-bold uppercase tracking-wider text-muted">Quatre façons de déclencher une alerte</h2>
          <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {DETECTORS.map((d) => (
              <li key={d.title} className="card card-interactive p-4">
                <span className="grid size-10 place-items-center rounded-xl bg-brand-600/12 text-brand-600"><Icon name={d.icon} size={20} /></span>
                <h3 className="mt-3 font-bold">{d.title}</h3>
                <p className="mt-1 text-sm text-muted">{d.text}</p>
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="flux" className="mt-12">
          <h2 id="flux" className="text-sm font-bold uppercase tracking-wider text-muted">Comment ça circule</h2>
          <ol className="mt-3 grid gap-2 sm:grid-cols-5">
            {FLOW.map((step, i) => (
              <li key={step.label} className="card flex items-center gap-3 p-3 sm:flex-col sm:items-start">
                <span className="flex items-center gap-2 text-brand-600"><Icon name={step.icon} size={18} /><span className="text-xs font-bold text-muted">{i + 1}</span></span>
                <span className="text-sm font-semibold">{step.label}</span>
              </li>
            ))}
          </ol>
          <p className="mt-3 text-sm text-muted">
            <strong className="text-ink">Voie directe :</strong> bouton SOS (position GPS, sans IA) <span aria-hidden="true">→</span> alerte <span aria-hidden="true">→</span> carte admin.
          </p>
        </section>

        <section aria-labelledby="limites" className="mt-12 grid gap-4 md:grid-cols-2">
          <div className="card p-5">
            <h2 id="limites" className="text-lg font-bold">Ce que fait Vigilis</h2>
            <ul className="mt-3 space-y-2 text-sm">
              {["Détecte la chute, la violence et l'incendie sur un flux caméra.", "Transmet un SOS avec la position de l'utilisateur.", "Alerte l'administrateur sur une carte, avec un historique des actions.", "Limite les fausses alertes : seuil et plusieurs fenêtres consécutives."].map((t) => (
                <li key={t} className="flex gap-2"><span className="mt-0.5 text-ok"><Icon name="check" size={16} /></span>{t}</li>
              ))}
            </ul>
          </div>
          <div className="card p-5">
            <h2 className="text-lg font-bold">Ce qu'il ne fait pas</h2>
            <ul className="mt-3 space-y-2 text-sm">
              <li className="flex gap-2"><span className="mt-0.5 text-warn"><Icon name="alert" size={16} /></span>Il ne prédit pas les situations à risque : il détecte et alerte.</li>
              <li className="flex gap-2"><span className="mt-0.5 text-warn"><Icon name="alert" size={16} /></span>Il ne remplace pas les services d'urgence.</li>
              <li className="flex gap-2"><span className="mt-0.5 text-warn"><Icon name="alert" size={16} /></span>La détection de vol est <strong>expérimentale</strong>.</li>
              <li className="flex gap-2"><span className="mt-0.5 text-warn"><Icon name="alert" size={16} /></span>Les performances mesurées sont limitées à des jeux publics et à quelques essais : elles ne garantissent rien sur une scène réelle.</li>
            </ul>
          </div>
        </section>

        <p className="mt-8 rounded-xl border border-line bg-surface-2 p-4 text-sm">
          <strong>24/7 = architecture cible.</strong> La disponibilité continue est un objectif d'architecture, pas une garantie de cette démonstration.
        </p>
      </main>
    </div>
  )
}
