// Service worker des notifications push : il affiche le message reçu et ouvre le tableau de bord au toucher.
// Il ne met rien en cache.
self.addEventListener('install', () => self.skipWaiting())

self.addEventListener('push', (event) => {
  let data = {}
  try {
    data = event.data.json().data || {}
  } catch {
    /* message illisible : on prévient quand même */
  }
  event.waitUntil(
    self.registration.showNotification(data.title || 'Vigilis', {
      body: data.body || "Ouvrez Vigilis pour voir l'alerte.",
      icon: '/icon-192.png',
      badge: '/icon-192.png',
      data: { url: '/admin' },
    }),
  )
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  // Adresse fixe : on n'ouvre jamais une adresse reçue dans le message.
  event.waitUntil(self.clients.openWindow('/admin'))
})
