// Mode démo : les vidéos restent dans ce navigateur (IndexedDB ; mémoire si indisponible, par exemple dans les tests).
const DB = 'vigilis.videos'
const STORE = 'videos'
const memory = new Map<string, Blob>()

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1)
    req.onupgradeneeded = () => req.result.createObjectStore(STORE)
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
}

async function run<T>(mode: IDBTransactionMode, op: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await open()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, mode)
    const req = op(tx.objectStore(STORE))
    tx.oncomplete = () => { db.close(); resolve(req.result) }
    tx.onerror = () => { db.close(); reject(tx.error) }
  })
}

const available = () => typeof indexedDB !== 'undefined'

export const videoStore = {
  async put(id: string, blob: Blob): Promise<void> {
    if (!available()) { memory.set(id, blob); return }
    await run('readwrite', (s) => s.put(blob, id))
  },
  async get(id: string): Promise<Blob | null> {
    if (!available()) return memory.get(id) ?? null
    return ((await run('readonly', (s) => s.get(id))) as Blob | undefined) ?? null
  },
  async remove(id: string): Promise<void> {
    if (!available()) { memory.delete(id); return }
    await run('readwrite', (s) => s.delete(id))
  },
  async clear(): Promise<void> {
    if (!available()) { memory.clear(); return }
    await run('readwrite', (s) => s.clear())
  },
}
