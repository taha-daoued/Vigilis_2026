// Vignettes d'incident générées en SVG : silhouettes stylisées, aucun vrai visage ni vraie image.
// Les zones de visage sont floutées pour illustrer le principe de protection de la vie privée.
// Option `skeleton` : superpose le squelette à 17 points (simulé) comme le ferait le service IA.
import { BONES, skeletonPoints } from '../lib/skeleton'
import type { IncidentType } from '../services'

function parse(url: string): { type: IncidentType; variant: number } {
  const [, type, variant] = url.split(':')
  return { type: (type as IncidentType) ?? 'violence', variant: Number(variant) || 0 }
}

const Person = ({ x, y, lean = 0, color = '#94a3b8' }: { x: number; y: number; lean?: number; color?: string }) => (
  <g transform={`translate(${x} ${y}) rotate(${lean})`}>
    <circle cx="0" cy="-26" r="7" fill={color} filter="url(#blur)" />
    <rect x="-7" y="-17" width="14" height="24" rx="5" fill={color} />
    <path d="M-7 -14 L-17 0 M7 -14 L17 -2" stroke={color} strokeWidth="5" strokeLinecap="round" />
    <path d="M-4 7 L-6 26 M4 7 L6 26" stroke={color} strokeWidth="5" strokeLinecap="round" />
  </g>
)

const Skeleton = ({ x, y, lean = 0 }: { x: number; y: number; lean?: number }) => {
  const pts = skeletonPoints(0, 0)
  return (
    <g transform={`translate(${x} ${y}) rotate(${lean})`} stroke="#4ade80" strokeWidth="0.9" fill="#4ade80" aria-hidden="true">
      {BONES.map(([a, b], k) => <line key={k} x1={pts[a][0]} y1={pts[a][1]} x2={pts[b][0]} y2={pts[b][1]} />)}
      {pts.map(([px, py], k) => <circle key={k} cx={px} cy={py} r="1.3" />)}
    </g>
  )
}

export function IncidentThumb({ url, className = '', skeleton = false }: { url: string; className?: string; skeleton?: boolean }) {
  const { type, variant } = parse(url)
  const shift = (variant % 4) * 6
  return (
    <svg viewBox="0 0 160 100" role="img" aria-label={`Vignette simulée : ${type}, visages floutés${skeleton && type !== 'sos' ? ', squelette superposé' : ''}`} className={`w-full rounded-lg ${className}`}>
      <defs>
        <filter id="blur"><feGaussianBlur stdDeviation="2.6" /></filter>
        <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1e293b" /><stop offset="1" stopColor="#0f172a" /></linearGradient>
      </defs>
      <rect width="160" height="100" fill="url(#bg)" />
      <rect y="78" width="160" height="22" fill="#0b1220" />
      {type === 'violence' && (<><Person x={62 + shift} y={62} lean={-12} color="#cbd5e1" /><Person x={92 + shift} y={62} lean={12} color="#94a3b8" />{skeleton && (<><Skeleton x={62 + shift} y={62} lean={-12} /><Skeleton x={92 + shift} y={62} lean={12} /></>)}</>)}
      {type === 'chute' && (<><g transform={`translate(${70 + shift} 80) rotate(-84)`}><Person x={0} y={0} color="#cbd5e1" /></g><Person x={128} y={62} color="#64748b" />{skeleton && (<><Skeleton x={70 + shift} y={80} lean={-84} /><Skeleton x={128} y={62} /></>)}</>)}
      {type === 'vol' && (<><rect x="14" y="20" width="44" height="4" fill="#475569" /><rect x="14" y="40" width="44" height="4" fill="#475569" /><rect x="14" y="60" width="44" height="4" fill="#475569" /><Person x={92 + shift} y={62} lean={6} color="#cbd5e1" /><rect x="104" y="56" width="12" height="9" fill="#0d9488" />{skeleton && <Skeleton x={92 + shift} y={62} lean={6} />}</>)}
      {type === 'incendie' && (<><path d="M80 20 C96 40 104 52 98 66 C94 76 66 76 62 66 C56 52 72 44 80 20 Z" fill="#c2410c" /><path d="M80 40 C88 52 90 60 86 68 C82 72 74 72 72 66 C70 58 76 52 80 40 Z" fill="#fbbf24" /></>)}
      {type === 'sos' && (<><rect x="62" y="14" width="36" height="66" rx="6" fill="none" stroke="#cbd5e1" strokeWidth="3" /><circle cx="80" cy="44" r="12" fill="#7c3aed" /><text x="80" y="49" textAnchor="middle" fontSize="13" fontWeight="800" fill="#fff">SOS</text></>)}
      <text x="6" y="94" fontSize="7" fill="#a3b0c8">Illustration simulée · visages floutés{skeleton && type !== 'sos' ? ' · squelette simulé' : ''}</text>
    </svg>
  )
}
