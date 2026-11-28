// Bande d'état : que se passe-t-il, qu'est-ce qui attend, le système fonctionne-t-il ?
import { memo } from 'react'
import { formatDuration } from '../lib/format'
import { meanTakeSeconds } from '../lib/stats'
import { isMock } from '../services'
import type { Camera, Incident, SystemHealth } from '../services'
import { SimulatedBadge } from './badges'

const AI_LABEL = { actif: '● Actif', degrade: '⚠ Dégradé (aucune caméra en ligne)', inactif: '✕ Inactif' } as const

function Stat({ label, value, extra }: { label: string; value: React.ReactNode; extra?: React.ReactNode }) {
  return (
    <div className="card stat-card min-w-32 flex-1 px-4 py-2 sm:flex-none">
      <p className="text-xl font-extrabold leading-none tracking-tight">{value}</p>
      <p className="mt-1 flex items-center gap-1.5 text-xs text-muted">{label}{extra}</p>
    </div>
  )
}

export const StatusBar = memo(function StatusBar({ incidents, cameras, health }: { incidents: Incident[]; cameras: Camera[]; health: SystemHealth | null }) {
  const mean = meanTakeSeconds(incidents)
  return (
    <section aria-label="État du système" className="flex flex-wrap items-stretch gap-2 border-b border-line bg-surface-2/30 px-3 py-2">
      <Stat label="À prendre en charge" value={incidents.filter((i) => i.status === 'nouveau' && !i.deferred).length} />
      <Stat label="En cours" value={incidents.filter((i) => i.status === 'en_cours').length} />
      <Stat label="Délai moyen de prise en charge" value={mean === null ? '—' : formatDuration(mean)} />
      <Stat label="Caméras en ligne" value={`${cameras.filter((c) => c.online).length}/${cameras.length}`} />
      <Stat label="Service IA" value={<span className="text-lg">{health ? AI_LABEL[health.aiService] : '…'}</span>} extra={isMock && <SimulatedBadge />} />
    </section>
  )
})
