import { isMock } from '../services'

export function DemoBanner() {
  if (!isMock) {
    return (
      <div className="bg-emerald-700 px-3 py-1.5 text-center text-xs font-semibold tracking-wide text-white" role="note">
        Mode connecté : backend FastAPI et Firestore réels
      </div>
    )
  }
  return (
    <div className="bg-gradient-to-r from-brand-600 to-[#7c3aed] px-3 py-1.5 text-center text-xs font-semibold tracking-wide text-white" role="note">
      Version démo : données simulées
    </div>
  )
}
