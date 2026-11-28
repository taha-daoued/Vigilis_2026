// Charge UNE page du journal, et la recharge à chaque changement signalé. Rien n'est chargé tant qu'aucun écran ne l'affiche.
import { useEffect, useState } from 'react'
import { incidentsApi } from '../services'
import type { LogPage, LogQuery } from '../services'

export function useLogs(query: LogQuery): { data: LogPage | null; error: string | null } {
  const key = JSON.stringify(query)
  const [state, setState] = useState<{ data: LogPage | null; error: string | null }>({ data: null, error: null })
  useEffect(() => {
    let alive = true
    let asked = 0
    let shown = 0
    const load = () => {
      const n = ++asked
      // une réponse plus ancienne que celle déjà affichée est ignorée
      incidentsApi.searchLogs(JSON.parse(key) as LogQuery).then(
        (data) => { if (alive && n > shown) { shown = n; setState({ data, error: null }) } },
        (e: unknown) => { if (alive && n > shown) setState((s) => ({ data: s.data, error: e instanceof Error ? e.message : 'Journal indisponible.' })) },
      )
    }
    load()
    const off = incidentsApi.subscribe(load)
    return () => { alive = false; off() }
  }, [key])
  return state
}
