# G002 independent status-page UX review

Verdict: **FAIL** — an older health check can overwrite the result of a newer check, leaving the page with a misleading status. This review covers the minimal development status screen, not future product workflows or design-system acceptance.

Reviewer: independent Codex review session; no application changes. Scenario: unauthenticated development environment status at `http://192.168.1.12:5173`, reviewed 2026-12-11. The reviewer did not verify Terra model identity or owner-device reachability.

## Finding

- **Major — concurrent re-checks can display an obsolete result.** Start one re-check, then start a second before the first completes. In an isolated browser, delay the first response, return `200 {"status":"ok"}` for the second, then return HTTP 503 for the first. The page first displays `OK`, then incorrectly changes to `Unavailable` based on the older response. The inverse ordering can show an obsolete `OK` after a newer failure. This conflicts with the truthful status requirement in docs 09 and 13. Cancel or disregard superseded requests, or prevent overlapping checks; verify both response orderings and recovery. No backend state was changed in this test.

## Evidence and checks

- Actual preview rendered `Development` and `Backend health: OK`; re-check is a native button and status has a polite live region. A keyboard Tab reached the button with a visible focus outline.
- At 1440x900, 1280x800 and 390x844, the healthy page was legible with no document-level horizontal overflow. At 390x844, a browser-intercepted HTTP 503 displayed an understandable unavailable message and retry control without horizontal overflow. The simulated 200% CSS zoom at 720x450 also had no document-level horizontal overflow; this is not a substitute for testing browser zoom.
- Screenshots: `review-desktop-1440.png`, `review-desktop-1280.png`, `review-mobile-390.png`, `review-mobile-dark.png`, and `review-mobile-error.png`. The dark error screenshot shows the simulated 503; other screenshots show the live healthy response. Screenshots were visually inspected in this review.
- Existing `desktop.png` was preserved. The status layout is appropriate for this bounded environment screen; no product-feature redesign is requested.

## Limits

This is not a full WCAG conformance audit. Screen-reader announcement behavior, automated accessibility scanning, measured contrast, real browser zoom, all standard viewport sizes, RU localization, and a full light/dark state matrix were not verified. Failure responses and response ordering were simulated only in the isolated review browser. Owner-device reachability, HMR, broader G002 lifecycle acceptance, and the project's required Terra reviewer identity remain separate gates.
