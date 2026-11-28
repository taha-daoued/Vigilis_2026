import { ExperimentalBadge } from '../components/badges'

// Valeurs recopiées des documents d'évaluation du dépôt (reports/evaluation.md, docs/EVALUATION_*.md, docs/INCENDIE.md).
// Elles ne sont pas calculées par l'application : les mettre à jour ici si une nouvelle mesure est faite.
const MODELS: { name: string; measured: string[]; limit: string }[] = [
  {
    name: 'Violence · VideoMAE affiné (modèle A, par défaut)',
    measured: ['Jeu public RLVS, 300 vidéos : rappel 99,3 %, spécificité 97,3 %, F1 0,984', 'Jeu AIRTLab, 70 clips : rappel 86 %, spécificité 40 %'],
    limit: 'Beaucoup de fausses alertes sur les gestes proches (câlins, saluts, sauts). Une bagarre jouée sans contact en intérieur n’a pas été détectée.',
  },
  {
    name: 'Chute · YOLO26n-pose et règles',
    measured: ['Jeu public, sujets de réglage : 34 chutes détectées sur 62 (immobilité 2 s)', 'Jeu public, sujet mis à part : 6 sur 17, aucune fausse alerte sur 20', 'Essai en direct sur webcam : 6 chutes sur 8'],
    limit: 'Fonction expérimentale : beaucoup de chutes manquées. Le sujet mis à part a été mesuré plusieurs fois, il n’est plus indépendant.',
  },
  {
    name: 'Feu et fumée · YOLO26n',
    measured: ['Test officiel D-Fire, image par image : feu, rappel 73,3 % et spécificité 99,9 %', 'Fumée : rappel 44,8 % et spécificité 99,3 %'],
    limit: 'Plus de la moitié des images avec fumée sont manquées. Le délai de détection sur une vraie séquence n’est pas mesuré.',
  },
]

const DELAYS: [string, string][] = [
  ['Chute, de l’événement à la réception de l’alerte', '7,1 s en médiane (7 alertes en direct)'],
  ['Violence, calcul d’une fenêtre sur ce PC sans carte graphique', 'environ 5,5 s'],
  ['Objectif de moins de 3 s', 'Non atteint'],
  ['Faux positifs par heure en conditions réelles', 'Non mesurés'],
  ['Vidéos tournées par l’équipe', 'Pas encore évaluées'],
]

const PRIVACY: [string, string][] = [
  ['HTTPS', 'Sur téléphone, par un tunnel de test ; pas d’hébergement permanent'],
  ['Rôles utilisateur / admin', 'Vérifiés par le serveur en mode connecté ; simulés en démo'],
  ['Floutage des visages', 'Non réalisé : les vidéos des témoins ne sont pas floutées'],
  ['Journal d’activité', 'Tenu par le serveur en mode connecté ; local en démo'],
  ['Durée de conservation', 'Vidéo témoin sans accord d’entraînement : supprimée après 7 jours. Pas de durée fixée pour le reste'],
  ['Consentement GPS', 'Demandé avant toute demande de position'],
]

export function AdminEvaluation() {
  return (
    <div className="mx-auto max-w-4xl space-y-6 p-4">
      <h1 className="text-2xl font-extrabold tracking-tight">Performance et conformité</h1>

      <section aria-labelledby="perf" className="card space-y-3 p-4">
        <h2 id="perf" className="font-bold">Mesures des modèles</h2>
        {MODELS.map((m) => (
          <article key={m.name} className="rounded-lg border border-line p-3 text-sm">
            <h3 className="font-semibold">{m.name}</h3>
            <ul className="mt-1 list-disc pl-5">{m.measured.map((x) => <li key={x}>{x}</li>)}</ul>
            <p className="mt-2"><span className="font-semibold text-warn"><span aria-hidden="true">⚠ </span>Limite : </span>{m.limit}</p>
          </article>
        ))}
        <p className="text-xs text-muted">Mesures faites du 18 au 25/11/2026 sur le PC de développement. Un score obtenu sur un jeu public ne prédit pas le résultat sur une autre scène.</p>
      </section>

      <section aria-labelledby="delai" className="card p-4">
        <h2 id="delai" className="font-bold">Délais et ce qui manque</h2>
        <dl className="mt-2 divide-y divide-line text-sm">
          {DELAYS.map(([k, v]) => <div key={k} className="flex flex-wrap justify-between gap-x-4 gap-y-1 py-2"><dt>{k}</dt><dd className="font-semibold">{v}</dd></div>)}
        </dl>
      </section>

      <section aria-labelledby="priv" className="card overflow-x-auto">
        <h2 id="priv" className="p-3 font-bold">Sécurité et vie privée</h2>
        <table className="w-full text-left text-sm">
          <thead className="bg-surface-2 text-xs uppercase text-muted"><tr><th scope="col" className="p-3">Mesure</th><th scope="col" className="p-3">État actuel</th></tr></thead>
          <tbody className="divide-y divide-line">
            {PRIVACY.map(([k, v]) => <tr key={k}><td className="p-3 font-semibold">{k}</td><td className="p-3">{v}</td></tr>)}
          </tbody>
        </table>
      </section>

      <section aria-labelledby="perim" className="card p-4">
        <h2 id="perim" className="font-bold">Périmètre</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
          <li>MVP : détection de violence, détection de chute / malaise, bouton SOS.</li>
          <li>Vol : module <ExperimentalBadge /> sans promesse de score.</li>
          <li>Le système détecte tôt et alerte vite ; il ne prédit pas.</li>
          <li>24/7 : architecture cible, pas une garantie.</li>
        </ul>
      </section>
    </div>
  )
}
