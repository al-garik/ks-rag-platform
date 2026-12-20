# Graph Report - ks-rag-platform  (2026-12-20)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 2361 nodes · 8223 edges · 89 communities (71 shown, 18 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 477 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `3c4c8467`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Sign-In and Registration
- Account Identity Verification
- Endpoint Dialog and State
- Credential Encoding and Entry
- Application Configuration and Migrations
- Admin User Registry
- Identity and Recovery Tests
- Direct Egress Connector
- Admin API Client
- Egress Authorization and Credentials
- Admin Binding Resolution
- Admin User Service
- Application Routing and Identity
- Frontend Bootstrap and Preferences
- Model Binding Configuration
- Model Adapter Streaming
- Credential Encryption and Custody
- Development Lifecycle Tests
- Endpoint Workspace
- Admin Team Management
- Model Adapter Contracts
- Test Service Compose Configuration
- Development Lifecycle Management
- Admin Command Dispatch
- Model Operation Contracts
- Account Entry Concurrency Tests
- Development CLI Commands
- Health and Runtime Configuration Tests
- Account Profile and Preferences
- Native Operation Budgeting
- PostgreSQL Lifecycle Probes
- Identity Credential Primitives
- PostgreSQL Connection Settings
- Bounded HTTP Response Streaming
- Frontend Package Configuration
- Model Response Adapters
- Account and Admin API
- Browser Admin Workflow Tests
- Application Startup and Readiness
- Browser Smoke and Workbench Tests
- TypeScript Compiler Configuration
- PostgreSQL Identity Probe
- Test Data Volumes
- Database Transactions and Concurrency
- Account Response Handoff
- Compose Configuration Validation
- Service Resource Limits
- PostgreSQL Migration CLI
- Admin User Workbench Tests
- Request and Origin Validation
- Development Compose Configuration
- Container Resource Budgets
- ArcadeDB Deployment Configuration
- Browser Probe Utilities
- Model Provider Experiment
- Account Entry Browser Tests
- Model Binding Browser Tests
- Vite Identity Route Configuration
- Disposable PostgreSQL Test Setup
- PostgreSQL Integration Tests
- Strict JSON Schema Validation
- Streaming Frame Lifecycle Tests
- Service Health Checks
- PostgreSQL Container Configuration
- Frontend Build and Test Scripts
- Account Session Handoff
- Browser Extension Manifest
- Identity Service Test Factory
- Identity Response Headers
- Admin Detail API
- Admin Team UI Actions
- Issuance Replay Protection
- Control Plane Baseline Migration
- Ordered Observation Utilities
- Migration Revision Fixtures
- Socket-Free Test Fixtures
- observe_ordered
- backend/__init__.py
- tests/__init__.py
- vite-env.d.ts
- ks-rag-platform-backend

## God Nodes (most connected - your core abstractions)
1. `rig()` - 156 edges
2. `initialized()` - 147 edges
3. `sql()` - 135 edges
4. `client()` - 120 edges
5. `post()` - 119 edges
6. `sign_in()` - 114 edges
7. `AccountEntry` - 66 edges
8. `dispatch()` - 64 edges
9. `create_app()` - 55 edges
10. `Identity` - 50 edges

## Surprising Connections (you probably didn't know these)
- `verify_blocklist()` --indirect_call--> `work()`  [INFERRED]
  research/s01_3_identity_probe.py → backend/app/identity/crypto.py
- `test_invite_freshness_binding_revocation_and_authority_loss()` --uses--> `Denied`  [INFERRED]
  tests/test_account_entry_postgres.py → backend/app/identity/service.py
- `test_invite_policy_atomic_role_team_and_canonical_collision()` --uses--> `Denied`  [INFERRED]
  tests/test_account_entry_postgres.py → backend/app/identity/service.py
- `test_operator_recovery_and_offline_admin_repair_rollback_receipts_and_restart()` --uses--> `Denied`  [INFERRED]
  tests/test_account_entry_postgres.py → backend/app/identity/service.py
- `test_recovery_dies_on_authority_change_or_when_stale_admin_issues()` --uses--> `Denied`  [INFERRED]
  tests/test_account_entry_postgres.py → backend/app/identity/service.py

## Import Cycles
- None detected.

## Communities (89 total, 18 thin omitted)

### Community 0 - "Sign-In and Registration"
Cohesion: 0.07
Nodes (80): allow_audit(), change(), fail_audit(), registration(), test_deadlines_rechecked_after_actual_database_wait_and_undo_writes(), run(), test_existing_account_first_audit_does_not_conflict_with_installation_fence(), run() (+72 more)

### Community 1 - "Account Identity Verification"
Cohesion: 0.06
Nodes (44): Ledger, Observation, Permit, Pin, Channel, close_writer(), entry(), frame() (+36 more)

### Community 2 - "Endpoint Dialog and State"
Cohesion: 0.07
Nodes (17): approved_phc(), verify(), verify_and_hash(), AccountEntry, eligible(), EntryProof, diagnostic(), main() (+9 more)

### Community 3 - "Credential Encoding and Entry"
Cohesion: 0.05
Nodes (60): SignedIn(), AdminDetail, AdminSearch, AdminUser, Profile, Role, PoolWorkspace(), close() (+52 more)

### Community 4 - "Application Configuration and Migrations"
Cohesion: 0.12
Nodes (55): key(), ordinary(), sign_in(), run(), test_invalid_proof_and_admitted_consumption_have_separate_budgets(), run(), counted(), run() (+47 more)

### Community 5 - "Admin User Registry"
Cohesion: 0.06
Nodes (64): account(), AdminCommand, adminDetail(), AdminPage, adminUser(), AuditEvent, AuthMode, authModes (+56 more)

### Community 6 - "Identity and Recovery Tests"
Cohesion: 0.09
Nodes (45): Lifetimes, BrowserPolicy, migration_config(), settings(), end(), test_production_profile_operator_repair_excludes_second_operator_and_browser(), run(), identity_loader() (+37 more)

### Community 7 - "Direct Egress Connector"
Cohesion: 0.11
Nodes (45): PreferencesPage(), Account, Endpoint, EndpointChange, identity, Person, Pool, PoolCursor (+37 more)

### Community 8 - "Admin API Client"
Cohesion: 0.10
Nodes (40): EgressConnector, chat_reply(), answer(), attempt(), dns(), observed(), record(), run() (+32 more)

### Community 9 - "Egress Authorization and Credentials"
Cohesion: 0.08
Nodes (36): useSecretForm(), LinkKind, LinkReceipt, LinkRecord, LinkState, linkStates, useAttempt(), hold() (+28 more)

### Community 10 - "Admin Binding Resolution"
Cohesion: 0.09
Nodes (15): AccountChanged, LastAdministrator, search_spec(), UnknownAccount, canonical_login(), Invalid, Unavailable, repair_input() (+7 more)

### Community 11 - "Admin User Service"
Cohesion: 0.09
Nodes (29): DenseSpace, SparseSpace, base_prefix(), canonical_id(), credential_edit(), EndpointConfig, occupied(), ChatSettings (+21 more)

### Community 12 - "Application Routing and Identity"
Cohesion: 0.14
Nodes (40): account(), activity(), admin_command(), admin_detail(), admin_invitations(), admin_receipt(), admin_recovery(), admin_search() (+32 more)

### Community 13 - "Frontend Bootstrap and Preferences"
Cohesion: 0.11
Nodes (20): AdminSession, GatewayDenied, authorize(), cancel(), capacity(), claim_inspector(), create(), finish() (+12 more)

### Community 14 - "Model Binding Configuration"
Cohesion: 0.11
Nodes (42): AccountRoute(), AdminRoute(), createRouter(), Entry(), Missing(), PasswordRoute(), Protected(), Root() (+34 more)

### Community 15 - "Model Adapter Streaming"
Cohesion: 0.09
Nodes (18): _address_allowed(), Audience, AudienceCredential, _Body, _check_deadline(), _DirectTransport, EgressApproval, Forwarding (+10 more)

### Community 16 - "Credential Encryption and Custody"
Cohesion: 0.10
Nodes (24): Probe, Reconciliation, VerifiedTermination, _checked(), _identity(), LocalRecovery, _Locked, main() (+16 more)

### Community 17 - "Development Lifecycle Tests"
Cohesion: 0.08
Nodes (34): Binding, BindingSettings, BindingValues, ConfigPage, ModelAdapter, ModelOperation, modelOperations, RegisteredModel (+26 more)

### Community 18 - "Endpoint Workspace"
Cohesion: 0.09
Nodes (29): dispose(), transaction(), settings(), test_concurrent_canonical_key_inserts(), probe(), waiter(), test_conditional_claim_order(), probe() (+21 more)

### Community 20 - "Admin Team Management"
Cohesion: 0.08
Nodes (20): IdentityHeaders, create_app(), lifespan(), readyz(), EndpointRegistry, ModelRegistry, PoolValues, schema_ready() (+12 more)

### Community 21 - "Model Adapter Contracts"
Cohesion: 0.05
Nodes (9): test_compose_ownership_accepts_only_exact_files_in_same_checkout(), test_dev_up_refreshes_only_the_backend_after_postgres_target_changes(), test_disposable_postgres_provisioning_failure_hides_credential_sql(), test_frontend_recovery_rejects_a_foreign_listener(), test_interrupt_before_process_is_recorded_terminates_the_spawned_child(), test_local_preview_requires_an_owned_loopback_listener(), test_postgres_target_rejects_mismatched_runtime_attachments(), test_retargeted_compose_alias_cannot_authorize_operations_from_another_checkout() (+1 more)

### Community 22 - "Test Service Compose Configuration"
Cohesion: 0.12
Nodes (26): AssistantMessage, Candidate, ChatComplete, ChatRequest, ContractValue, DenseRequest, DenseResult, DenseSpaceSettings (+18 more)

### Community 23 - "Development Lifecycle Management"
Cohesion: 0.10
Nodes (32): Team, TeamAudit, TeamCursor, AdminTeams(), close(), refresh(), auditLabel, CommandRow() (+24 more)

### Community 24 - "Admin Command Dispatch"
Cohesion: 0.09
Nodes (18): AdminUsers, projection(), history(), page(), receipt(), reconciliation(), record(), recovery_targets() (+10 more)

### Community 25 - "Model Operation Contracts"
Cohesion: 0.18
Nodes (27): AdapterManifest, _arguments_text(), _array(), _chat_payload(), _chat_result(), _chat_stream(), _check_request(), _dense_result() (+19 more)

### Community 26 - "Account Entry Concurrency Tests"
Cohesion: 0.16
Nodes (27): api_health_ok(), app_environment(), check_port(), check_ports(), dev_up(), frontend_host(), frontend_is_live(), identity_environment() (+19 more)

### Community 27 - "Development CLI Commands"
Cohesion: 0.08
Nodes (26): mount(), initializeLocale(), LegacyPreference, PanelBounds, PanelPreference, readPreference(), usePanelPreference(), OptionalSplit() (+18 more)

### Community 28 - "Health and Runtime Configuration Tests"
Cohesion: 0.21
Nodes (30): BindingResolver, admin(), registered(), reject(), restart(), test_concurrent_commits_and_rollback_produce_whole_pins(), run(), test_contracts_and_shared_alias_capacity() (+22 more)

### Community 29 - "Account Profile and Preferences"
Cohesion: 0.14
Nodes (9): CredentialRef, Custody, CustodyError, Envelope, load_key(), OperatorKeys, page(), test_upgrade_and_restart_with_exact_credential_ref() (+1 more)

### Community 30 - "Native Operation Budgeting"
Cohesion: 0.21
Nodes (25): invoke(), chat_body(), reply(), run(), test_auth_mode_and_key_mismatch_never_sends(), test_cancel_before_headers_and_concurrent_reuse(), bounded(), check() (+17 more)

### Community 31 - "PostgreSQL Lifecycle Probes"
Cohesion: 0.18
Nodes (27): compose(), compose_snapshot(), compose_up(), container_labels(), db_upgrade(), dev_down(), dev_logs(), dev_processes_healthy() (+19 more)

### Community 32 - "Identity Credential Primitives"
Cohesion: 0.06
Nodes (31): name, name, name, name, name, restart, volumes, name (+23 more)

### Community 33 - "PostgreSQL Connection Settings"
Cohesion: 0.14
Nodes (22): assert_build_context_exclusions(), assert_project(), assert_separation(), check(), effective_config(), host_memory_bytes(), main(), report_memory_budget() (+14 more)

### Community 34 - "Bounded HTTP Response Streaming"
Cohesion: 0.10
Nodes (13): load_managed_postgres(), PostgresConfigurationError, PostgresConnectionError, PostgresSettings, open_connection(), managed_environment(), test_connection_cancellation_propagates_without_driver_frames(), scenario() (+5 more)

### Community 35 - "Frontend Package Configuration"
Cohesion: 0.08
Nodes (29): devDependencies, axe-core@4.12.1, playwright-core@1.66.0, @types/react@19.3.3, @types/react-dom@19.3.0, typescript@5.9.3, vite@8.4.2, @vitejs/plugin-react@6.3.1 (+21 more)

### Community 36 - "Model Response Adapters"
Cohesion: 0.11
Nodes (11): IncompatibleSchema, main(), MigrationBusy, UnversionedDatabase, upgrade(), run_upgrade(), database_revisions(), schema_head() (+3 more)

### Community 37 - "Account and Admin API"
Cohesion: 0.07
Nodes (23): Axis, test_a_real_native_verify_keeps_slot_after_request_cancellation(), test_account_body_is_handed_off_while_authority_is_locked(), test_account_response_denied_if_logout_wins_before_handoff(), test_bootstrap_expiry_is_checked_after_observed_lock_wait(), test_bootstrap_partial_authority_quarantines_operator_and_setup(), test_bootstrap_rollback_and_missing_marker_fail_closed(), test_clock_write_permission_denies_session_issuance_then_recovers() (+15 more)

### Community 38 - "Browser Admin Workflow Tests"
Cohesion: 0.12
Nodes (23): request(), team(), history(), invite(), page(), test_concurrent_same_issue_id_has_one_commit_and_no_second_bearer(), run(), test_freshness_expires_between_commit_and_receipt() (+15 more)

### Community 39 - "Application Startup and Readiness"
Cohesion: 0.14
Nodes (14): admit_phc(), decode_bearer(), login_key(), opaque_hash(), read_shard(), require(), tail(), verify_blocklist() (+6 more)

### Community 40 - "Browser Smoke and Workbench Tests"
Cohesion: 0.11
Nodes (11): checked_directory(), NativeBudget, NativeSlot, work(), test_failed_submission_never_uses_or_closes_the_released_permit(), scenario(), fail_start(), test_first_thread_failure_retains_no_inputs_and_bounds_repeated_submits() (+3 more)

### Community 41 - "TypeScript Compiler Configuration"
Cohesion: 0.14
Nodes (9): _bad_constant(), _buffered(), _chunks(), _close(), decode_json(), events(), _handoff(), read_json() (+1 more)

### Community 42 - "PostgreSQL Identity Probe"
Cohesion: 0.16
Nodes (14): digest(), new_token(), password_bytes(), test_password_and_token_contract(), run(), regressed(), run(), run() (+6 more)

### Community 43 - "Test Data Volumes"
Cohesion: 0.15
Nodes (14): Session, test_account_body_is_not_sent_if_synchronous_handoff_runs_late(), scenario(), observe(), send(), test_account_handoff_timeout_cancels_suspended_body_send(), scenario(), measure() (+6 more)

### Community 44 - "Database Transactions and Concurrency"
Cohesion: 0.20
Nodes (15): TextDelta, Body, chunk(), consume(), event(), native(), sse(), stream_frames() (+7 more)

### Community 45 - "Account Response Handoff"
Cohesion: 0.14
Nodes (4): AdapterRef, RevisionRef, Fixture, Sender

### Community 46 - "Compose Configuration Validation"
Cohesion: 0.33
Nodes (7): verifyAdminTeams(), choose(), skipToEntry(), button(), verifyEndpoints(), measure(), verifyCandidateWorkflow()

### Community 47 - "Service Resource Limits"
Cohesion: 0.12
Nodes (7): assertInfrastructure(), verifyPools(), input, messages, protocol, username, viewports

### Community 48 - "PostgreSQL Migration CLI"
Cohesion: 0.11
Nodes (17): compilerOptions, esModuleInterop, forceConsistentCasingInFileNames, isolatedModules, jsx, lib, module, moduleResolution (+9 more)

### Community 49 - "Admin User Workbench Tests"
Cohesion: 0.12
Nodes (17): name, name, name, name, name, name, name, name (+9 more)

### Community 50 - "Request and Origin Validation"
Cohesion: 0.21
Nodes (11): flock_owners(), listener(), p95(), ready(), resident_bytes(), run(), attempt(), monitor() (+3 more)

### Community 51 - "Development Compose Configuration"
Cohesion: 0.17
Nodes (8): fields(), read_json(), valid_token(), BadTransport, canonical_ip(), header(), origin_parts(), test_only_trusted_peer_can_assert_https_and_source()

### Community 52 - "Container Resource Budgets"
Cohesion: 0.17
Nodes (10): drop_test_postgres_profile(), ensure_service_env(), isolated_postgres(), provision_test_postgres(), start_process(), test_postgres_sql(), write_process_log(), frontend() (+2 more)

### Community 53 - "ArcadeDB Deployment Configuration"
Cohesion: 0.14
Nodes (14): cap_add, environment, image, restart, ulimits, volumes, CLICKHOUSE_DB, CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT (+6 more)

### Community 54 - "Browser Probe Utilities"
Cohesion: 0.14
Nodes (4): verifyAccountEntry(), verifyAdminLinks(), styleHeight(), verifyProfile()

### Community 55 - "Model Provider Experiment"
Cohesion: 0.18
Nodes (4): verifyAdminUsers(), focused(), size(), verifyUsersWorkbench()

### Community 56 - "Account Entry Browser Tests"
Cohesion: 0.17
Nodes (5): AccountResponse, handoff(), failure(), projection(), snapshot()

### Community 57 - "Model Binding Browser Tests"
Cohesion: 0.14
Nodes (8): AlreadyIssued, EndpointCapacityOccupied, EndpointChanged, EndpointCredentialConflict, EndpointMissing, EndpointPoolUnavailable, PoolChanged, PoolMissing

### Community 58 - "Vite Identity Route Configuration"
Cohesion: 0.17
Nodes (11): internal, name, networks, default, services, valkey, command, image (+3 more)

### Community 59 - "Disposable PostgreSQL Test Setup"
Cohesion: 0.27
Nodes (12): limits, limits, cpus, memory, limits, limits, limits, x-resources (+4 more)

### Community 60 - "PostgreSQL Integration Tests"
Cohesion: 0.18
Nodes (11): deploy, environment, image, restart, volumes, deploy, resources, ARCADEDB_SETTINGS (+3 more)

### Community 61 - "Strict JSON Schema Validation"
Cohesion: 0.20
Nodes (7): entry, call(), child, evaluate(), input, last, waiters

### Community 62 - "Streaming Frame Lifecycle Tests"
Cohesion: 0.29
Nodes (7): newOperationId(), EndpointWorkspace(), close(), refresh(), Verification(), denied(), send()

### Community 63 - "Service Health Checks"
Cohesion: 0.49
Nodes (8): btn(), chooseReference(), detailButton(), editButton(), verifyModels(), add(), pickPool(), register()

### Community 64 - "PostgreSQL Container Configuration"
Cohesion: 0.20
Nodes (4): guardIdentityRequests(), identityRoutes, modelConfigRoute, singularIdentityHeaders

### Community 67 - "Browser Extension Manifest"
Cohesion: 0.56
Nodes (9): healthcheck, healthcheck, interval, retries, start_period, test, timeout, healthcheck (+1 more)

### Community 68 - "Identity Service Test Factory"
Cohesion: 0.25
Nodes (8): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, environment, image, restart, volumes, postgres

### Community 69 - "Identity Response Headers"
Cohesion: 0.39
Nodes (7): equal(), ProfileForm(), edit(), persist(), saveAndLeave(), stay(), submit()

### Community 71 - "Admin Team UI Actions"
Cohesion: 0.29
Nodes (3): isolated(), pki(), safe_dials()

### Community 73 - "Issuance Replay Protection"
Cohesion: 0.33
Nodes (5): background, service_worker, manifest_version, name, version

### Community 74 - "Control Plane Baseline Migration"
Cohesion: 0.40
Nodes (4): account_id(), revision(), read_version(), registry_version()

### Community 78 - "observe_ordered"
Cohesion: 0.50
Nodes (4): attempt(), fence(), park(), _receipt()

## Knowledge Gaps
- **1 isolated node(s):** `ks-rag-platform-backend`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 616 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **18 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `initialized()` connect `Sign-In and Registration` to `Application Configuration and Migrations`, `Account and Admin API`, `Browser Admin Workflow Tests`, `Identity and Recovery Tests`, `PostgreSQL Identity Probe`, `Request and Origin Validation`, `Health and Runtime Configuration Tests`, `Account Profile and Preferences`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `client()` (e.g. with `main()` and `scenario()`) actually correct?**
  _`client()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **What connects `ks-rag-platform-backend` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `Sign-In and Registration` be split into smaller, more focused modules?**
  _Cohesion score 0.075 - nodes in this community are weakly interconnected._
- **Why does `rig()` connect `Sign-In and Registration` to `Application Configuration and Migrations`, `Account and Admin API`, `Browser Admin Workflow Tests`, `Identity and Recovery Tests`, `Model Response Adapters`, `PostgreSQL Identity Probe`, `Request and Origin Validation`, `Health and Runtime Configuration Tests`?**
  _High betweenness centrality (0.017) - this node is a cross-community bridge._
- **Should `Account Identity Verification` be split into smaller, more focused modules?**
  _Cohesion score 0.056134723336006415 - nodes in this community are weakly interconnected._
- **Why does `sql()` connect `Sign-In and Registration` to `Application Configuration and Migrations`, `Account and Admin API`, `Browser Admin Workflow Tests`, `Identity and Recovery Tests`, `PostgreSQL Identity Probe`, `Account Response Handoff`, `vite-env.d.ts`, `Request and Origin Validation`, `Health and Runtime Configuration Tests`, `Account Profile and Preferences`?**
  _High betweenness centrality (0.017) - this node is a cross-community bridge._