// The only proof store. No credentials in router state, browser storage or logs.
const proofPattern = /^[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]$/
export const validProof = (value: string) => value.length === 43 && proofPattern.test(value)
let proof: string | undefined
const listeners = new Set<() => void>()
export function readProof() { return proof }
export function subscribeProof(listener: () => void) {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}
function changeProof(value?: string) {
  proof = value
  for (const listener of listeners) listener()
}
export function clearProof() { changeProof() }
export function scrubProof() {
  const { pathname, search, hash } = location
  if (hash.startsWith('#proof=')) {
    history.replaceState(history.state, '', pathname + search)
    const value = hash.slice(7)
    changeProof(pathname === '/setup' && !search && validProof(value) ? value : undefined)
  } else if (pathname !== '/setup' || hash) {
    clearProof()
  }
}

// A non-secret receipt is kept per tab across reloads while commit is uncertain.
// Loss of storage must not result in a dispatch with no way to reconcile it.
const receiptKey = 'ks-workbench:pending-setup'
const uuidV4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
export function readReceipt() {
  try {
    const id = sessionStorage.getItem(receiptKey)
    if (id?.length === 36 && uuidV4.test(id)) return id
  } catch { /* report a storage error before any dispatch */ }
  return undefined
}
export function saveReceipt(id: string) {
  sessionStorage.setItem(receiptKey, id)
  if (readReceipt() !== id) throw new Error('receipt storage unavailable')
}
export function clearReceipt() {
  try { sessionStorage.removeItem(receiptKey) } catch { /* a retained receipt never grants access */ }
}
