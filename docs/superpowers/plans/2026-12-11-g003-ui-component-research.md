# G003 R11 UI Component and Interaction Research Plan

> **Historical plan, superseded 2026-12-12:** The owner authorized early G003 research closure. Do not execute the remaining mock checklists or treat unperformed acceptance items as passed. See [G003 closure](../../execution/reviews/G003/CLOSURE.md) and [ADR-0003](../../../decisions/ADR-0003-G003-UI-RESEARCH-CLOSURE.md). G004 is planned separately in a fresh session.

> **For agentic workers:** Use superpowers:executing-plans for this bounded research goal. Do not implement the production Design System or application screens.

**Goal:** Select evidence-backed shared UI components and visual patterns for a Russian-first research workspace without implementing its future product features.

**Architecture:** Evaluate candidate components inside the same shell and interaction constraints, with representative showcase states and browser evidence. Separate capability evidence from visual preference; owner approves the visual direction.

**Tech Stack:** Use the application stack and minimal running application shell selected/provided by G001 and G002; component candidates remain open.

**Spec:** docs/execution/goals/G003.md; docs/09-UX.md; docs/13-UI-STANDARD.md; docs/11-RESEARCH-ACCEPTANCE.md (R11).

## Global Constraints

- Reuse the single owner-accessible preview and the fixed ports from docs 17.
- RU/EN, keyboard navigation, visible focus, contrast and responsive behavior are required.
- Verify exact OSS license and paid add-on boundaries.
- Showcase data must be synthetic and clearly development-only.
- No standalone disposable application, duplicate of accepted components, or production claim from screenshots alone.
- Follow the compact professional workspace direction and layout/accessibility targets in docs 13; avoid generic dashboard patterns.

## Review Focus

- Dense grid fails at any prescribed viewport or 200% zoom — capture and inspect actual browser result.
- Keyboard path or focus management breaks in table/dialog/split view — verify with keyboard.
- RU/EN expansion changes layout or leaves untranslated labels — exercise both languages.
- Candidate's advertised grid/virtualization capability is paid or unavailable — verify package and edition.
- Showcase mock leaks into production behavior — verify source boundary and record it for G004.

---

### Task 1: Map R11 requirements to concrete interactions

- [ ] Define representative workflows for dense collection/KU exploration, agent research workspace, complex report/evidence inspection, source-versus-interpretation HITL review, and long-running job management.
- [ ] Derive all seven viewport sizes, 200% zoom, keyboard and accessibility checks from doc 13.
- [ ] Record candidate packages and exact license/add-on questions before prototyping.

### Task 2: Exercise candidate components in the selected shell

- [ ] Use G002's one shared app to compare candidates; implement only the smallest synthetic showcase interactions needed. Do not build multiple frontends or full workflow features.
- [ ] Use synthetic dense data and explicitly labeled mock states.
- [ ] Capture 1920x1080, 1440x900, 1280x800, 1024x768, 768x1024, 390x844 and 200% zoom, RU/EN, both themes, keyboard paths, optical alignment, typography and information density.
- [ ] Check loading, empty, error, stale/offline and reconnect behavior for relevant showcase interactions.

### Task 3: Verify license and capability evidence

- [ ] Record package version, license source, commercial-use conditions and any paid features.
- [ ] Verify table pagination/virtualization, localization, accessibility hooks and styling constraints against the actual candidate version.
- [ ] Distinguish built-in support, project integration work and unsupported behavior.

### Task 4: Recommend and obtain the visual checkpoint

- [ ] Produce a short evidence matrix with recommendation, limitations and screenshot paths.
- [ ] Have Terra ux_architect independently inspect actual rendered evidence and report findings.
- [ ] Present visual direction for owner approval; do not treat agent review as owner approval.
- [ ] Record G003 result and commit reviewed evidence. G004 remains blocked until the direction is approved.

**Completion evidence:** R11 candidate and license recommendation is reproducible; rendered keyboard/responsive/localization evidence exists; Terra review and explicit owner direction are recorded; unresolved issues are listed.
