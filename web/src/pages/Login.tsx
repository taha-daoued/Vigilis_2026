import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { authApi, isMock } from '../services'
import type { Role } from '../services'
import { DemoBanner } from '../components/DemoBanner'
import { BrandMark } from '../components/Icon'
import { ThemeToggle } from '../components/ThemeToggle'
import { useSession } from '../stores/session'

export function Login() {
  const navigate = useNavigate()
  const location = useLocation()
  const state = (location.state ?? {}) as { message?: string; from?: string; role?: Role }
  const { login, loginAs } = useSession()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)

  const go = (role: Role) => navigate(role === 'admin' ? '/admin' : '/app', { replace: true })

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    try {
      go((await login(email, password)).role)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Connexion impossible.')
    }
  }
  const prefill = (role: Role) => {
    const acc = authApi.demoAccounts().find((a) => a.role === role)!
    setEmail(acc.email)
    setPassword(acc.password)
  }

  return (
    <div className="hero-bg min-h-full text-ink">
      <DemoBanner />
      <main className="page-enter mx-auto max-w-md px-4 py-10">
        <div className="flex items-center justify-between"><Link to="/" className="text-sm font-semibold text-brand-600 hover:underline">← Accueil</Link><ThemeToggle /></div>
        <div className="mt-6 flex items-center gap-3"><BrandMark size={44} /><h1 className="text-3xl font-extrabold">Connexion</h1></div>
        <p className="mt-2 text-sm text-muted">
          {isMock ? 'Authentification simulée en V1 : seuls les deux comptes démo fonctionnent.' : 'Connectez-vous avec votre compte Vigilis.'}
        </p>
        {state.message && <p role="alert" className="mt-4 rounded-lg border border-danger p-3 text-sm font-semibold text-danger">{state.message}</p>}

        <form onSubmit={submit} className="card mt-5 space-y-4 p-5">
          <label className="block text-sm font-semibold">
            E-mail
            <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)}
              className="field" />
          </label>
          <label className="block text-sm font-semibold">
            Mot de passe
            <input type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)}
              className="field" />
          </label>
          {error && <p role="alert" className="text-sm font-semibold text-danger">{error}</p>}
          <button type="submit" className="btn btn-primary w-full">Se connecter</button>
        </form>

        {isMock && <section className="card mt-4 space-y-3 p-5" aria-labelledby="demo">
          <h2 id="demo" className="text-sm font-bold uppercase tracking-wider text-muted">Comptes démo</h2>
          <div className="flex flex-col gap-2">
            <button className="btn" onClick={() => void loginAs('user').then(() => go('user'))}>Se connecter en tant qu'utilisateur</button>
            <button className="btn" onClick={() => void loginAs('admin').then(() => go('admin'))}>Se connecter en tant qu'admin</button>
          </div>
          <p className="text-xs text-muted">Ou pré-remplir le formulaire :
            {' '}<button className="underline" onClick={() => prefill('user')}>utilisateur</button>
            {' · '}<button className="underline" onClick={() => prefill('admin')}>admin</button>
          </p>
        </section>}
      </main>
    </div>
  )
}
