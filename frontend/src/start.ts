import { clearProof, scrubProof } from './identity/bootstrap'

// Register before mounting the router. Same-document links must also replace, not retain, a proof.
scrubProof()
window.addEventListener('hashchange', scrubProof)
window.addEventListener('popstate', scrubProof)
window.addEventListener('pagehide', clearProof)
void import('./main').then(({ mount }) => mount())
