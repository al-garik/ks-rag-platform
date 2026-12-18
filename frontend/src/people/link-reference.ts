import type { LinkKind } from '../identity/api'

// Tab-local reconciliation only: this client-generated ID confers no authority.
// Never put the link, its fields or an admin session credential in storage.
const operation = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
const key = (actor: string, kind: LinkKind) => `ks-workbench:pending-link:${actor}:${kind}`
export function readLinkReference(actor: string, kind: LinkKind) {
  try {
    const id = sessionStorage.getItem(key(actor, kind))
    if (id?.length === 36 && operation.test(id)) return id
  } catch { /* the issue dialog checks that it can save before dispatch */ }
  return undefined
}
export function saveLinkReference(actor: string, kind: LinkKind, id: string) {
  sessionStorage.setItem(key(actor, kind), id)
  if (readLinkReference(actor, kind) !== id) throw new Error('receipt storage unavailable')
}
export function clearLinkReference(actor: string, kind: LinkKind) {
  try { sessionStorage.removeItem(key(actor, kind)) } catch { /* never grants authority */ }
}
