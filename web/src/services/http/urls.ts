// Adresse de l'API : absolue (http://localhost:8000, développement) ou relative (/api, tunnel : une seule adresse publique).

/** Adresse du WebSocket correspondant à l'API : ws:// pour http://, wss:// pour https://, y compris à partir d'un chemin relatif. */
export function wsUrl(apiUrl: string, pageUrl: string): string {
  const url = new URL(`${apiUrl.replace(/\/$/, '')}/ws`, pageUrl)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  return url.toString()
}
