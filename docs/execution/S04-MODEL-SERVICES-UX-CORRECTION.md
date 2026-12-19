# S04 model-services UX correction

Owner requested implementation after the [separate audit](S04-MODEL-SERVICES-UX-AUDIT.md). This is a bounded configuration-UI follow-up on `cedba3c`; it does not activate S04.5b or change send authority.

## Correct now

- Lead Model services with Endpoints; explain that shared pools are optional. Provide “Add endpoint using this pool” on enabled pool details, preselect the pool, and allow clearing/changing it. Use the existing endpoint creation receipt to show the newly saved endpoint and its persistent Add model next action; keep the endpoint prefill. Keep direct access to every workspace.
- Show operations and saved/not-verified status in the model list; keep actionable blockers and ordinary configuration visible. Put internal IDs, revisions and wire paths in a consistent expandable technical section. Improve endpoint/pool choice labels and explain credential transport (the later policy correction allows approved local HTTP and warns about plaintext) for use; do not infer trust or authentication or assume capabilities. Stay in the existing responsive Workbench and keep authorization and save behavior authoritative.

## Carry forward, not implement here

- **S04.5d:** real connection and operation verification, supported discovery/manual exact ID, explicit safe presets and verified metadata, actionable status and enablement. Do not invent readiness, occupancy, discovery or tested settings in this correction. Confirm lookup across all authorized pages before presenting global search; prioritize it alongside actual multi-record setup/seed import. No global-search facade over one page.
- **S04.6a/b:** verified explicit selections, profile dependencies/repair, bulk import and consistent reuse of operator-entered settings. No inference of shared capacity from a URL or model name.
- **S07.3/S08.5:** select OCR for actual scanned/mixed PDF consumers; distinguish local parser dependency from remote typed Gateway operation. Carry forward provenance, coverage, missing/degraded backend behavior and confidential-data limits from the audit. No generic OCR screen.

## Bounded acceptance

Run typecheck/build and affected managed API checks if the list projection changes. Use synthetic isolated browser flows: empty no-pool route; enabled shared pool → prefilled endpoint (clearable) → saved endpoint → prefilled model; model operation/status summary and technical disclosure; same EN/RU and narrow/wide Workbench behavior, keyboard focus, inline validation, ordinary denial and stale save. No owner credentials or preview fixtures. Stop for owner review of rendered changes before extending them; independent source and rendered UX review as applicable.

## Implementation and verification

- Model services now opens Endpoints. Capacity pools explains when a pool is optional; enabled pool details can start endpoint creation with the pool preselected and editable. The authorized create receipt selects the saved endpoint, opens its details, and gives focus to the inspector. Closing returns focus to the saved endpoint's Details button. Add model carries the endpoint forward. The model empty picker links to configuration when it can establish there are no eligible choices; paging is not presented as global search.
- Endpoint and model details put IDs, raw paths and other diagnostic fields under Technical details. Model rows show configured operations and not-enabled/embedding-version-needed status; the endpoint explains that credentials cannot be sent over plain HTTP. The model list adds only the distinct typed operations of the current bindings through the existing admin API. No migration, authority changes or provider IO.

```sh
npm run build
python3 scripts/dev.py test-e2e --models-only
python3 scripts/dev.py test-e2e --endpoints-only
python3 scripts/dev.py test-e2e --pools-only
PYTHONPATH="$PWD" PYTEST_ADDOPTS='-q --tb=short -k "model_bindings_postgres or model_endpoints_postgres or model_capacity_pools_postgres or binding_resolution"' make test-integration
git diff --check
```

- Build and diff check passed; existing Vite chunk-size advisory. Managed checks: **16 passed, 344 deselected**, existing Starlette warning. Isolated Models, Pools and Endpoints all passed on corrected runs. Initial browser issues were receipt-body timing in the fixture, duplicate link labels, a pool geometry assertion during resize, missing focus return on the automatically opened endpoint inspector, and an unscoped narrow pool-list selector. The final focused Endpoints run passed the actual shared-pool and keyless/keyed journeys, focus return, stale save, RU dark narrow layout and ordinary-user denial. No live verification, scheduling or provider traffic.
- Independent Quality (`gpt-6-luna`, `20261219-153545-2f8742`): **PASS** on source/build/AST review before the final endpoint focus adjustment; no managed run by this reviewer. Independent rendered UX (`gpt-6.2-sol`, `20261219-154114-522d0f`): **PASS** for the independently run Models/no-pool journey (`python3 scripts/dev.py test-e2e --models-only`) and actual desktop/narrow synthetic captures. Endpoints narrow/full acceptance was blocked at the time of that independent review; later lead endpoint rerun passed, but was not independently repeated. Follow-up for S04.5d: make test state explicit in model rows alongside enablement; improve full URL scanning in narrow details without losing diagnostic access.
- LAN readiness returned HTTP 200; owned preview database returned `0|0|0` for registrations, endpoints and bindings under read-only SQL. No preview fixtures. Stop for owner review; no stage activation, commit or push.

## Owner acceptance

Owner accepted this setup correction on 2026-12-19 and authorized commit and push. Integrated implementation `4bd8bf222a37118a6aee1df46ad20f10a45e0bc7`. The earlier W09 evidence limitations remain as recorded; no post-fix independent Endpoints rerun or unperformed check is claimed. Next steps are documented above and do not activate S04.5b or permit live traffic.
