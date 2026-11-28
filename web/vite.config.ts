import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vitest/config'
import { VitePWA } from 'vite-plugin-pwa'

// Mode « tunnel » (test sur téléphone) : une seule adresse publique. Le serveur local sert l'interface et relaie /api
// (WebSocket compris) vers le backend, qui reste accessible depuis ce PC seulement.
const proxy = {
  '/api': {
    target: process.env.VIGILIS_PROXY_TARGET ?? 'http://127.0.0.1:8000',
    ws: true,
    rewrite: (path: string) => path.replace(/^\/api/, ''),
  },
}

// Application 100 % statique : le service worker met en cache le « shell » pour le mode hors ligne.
export default defineConfig(({ mode }) => {
  const demo = mode !== 'http' && mode !== 'tunnel'
  return {
    plugins: [
      react(),
      tailwindcss(),
      VitePWA({
        registerType: 'autoUpdate',
        // Tunnel : pas de cache. La page d'avertissement de ngrok bloque les mises à jour du service worker et le
        // téléphone garderait l'ancienne version. Ce worker se désinstalle et vide le cache.
        selfDestroying: mode === 'tunnel',
        includeAssets: ['favicon.svg', 'icon-192.png'],
        manifest: {
          name: 'Vigilis',
          short_name: 'Vigilis',
          description: demo ? 'Détection et signalement des situations à risque (version démo, données simulées).' : 'Détection et signalement des situations à risque (prototype).',
          lang: 'fr',
          start_url: '/app',
          scope: '/',
          display: 'standalone',
          background_color: '#f4f6fb',
          theme_color: '#0b1220',
          icons: [
            { src: 'icon-192.png', sizes: '192x192', type: 'image/png' },
            { src: 'icon-512.png', sizes: '512x512', type: 'image/png' },
            { src: 'icon-512-maskable.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
          ],
        },
        workbox: {
          globPatterns: ['**/*.{js,css,html,svg,png,webmanifest}'],
          navigateFallback: '/index.html',
          navigateFallbackDenylist: [/^\/api\//], // les appels au backend ne sont jamais remplacés par la page
        },
      }),
      {
        name: 'vigilis-titre',
        transformIndexHtml: (html: string) => (demo ? html : html.replace('Vigilis — version démo', 'Vigilis').replace(' Version démo, données simulées.', '')),
      },
    ],
    // Hôtes de tunnel acceptés par le serveur d'aperçu (il refuse sinon tout nom inconnu).
    preview: { proxy, allowedHosts: ['.trycloudflare.com', '.ngrok-free.app', '.ngrok-free.dev', '.ngrok.app', '.ngrok.dev'] },
    server: { proxy },
    test: { environment: 'node', include: ['src/**/*.test.ts'] },
  }
})
