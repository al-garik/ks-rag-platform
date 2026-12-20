# Graph Report - ks-rag-platform  (2026-12-19)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 2160 nodes · 7398 edges · 86 communities (68 shown, 18 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 435 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `e2c14341`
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
- Identity Database Migrations
- Admin Team Management
- Model Adapter Contracts
- Test Service Compose Configuration
- Development Lifecycle Management
- Admin Command Dispatch
- Model Operation Contracts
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
- Admin User UI Actions
- Issuance Replay Protection
- Control Plane Baseline Migration
- Ordered Observation Utilities
- Migration Revision Fixtures
- observe_ordered
- test_observed_bootstrap_freshness_and_idle_expiry_survive_clock_rollback_and_restart
- ks-rag-platform-backend

## God Nodes (most connected - your core abstractions)
1. `rig()` - 154 edges
2. `initialized()` - 143 edges
3. `sql()` - 133 edges
4. `client()` - 113 edges
5. `post()` - 112 edges
6. `sign_in()` - 105 edges
7. `AccountEntry` - 67 edges
8. `create_app()` - 52 edges
9. `dispatch()` - 52 edges
10. `Identity` - 50 edges

## Surprising Connections (you probably didn't know these)
- `verify_blocklist()` --indirect_call--> `work()`  [INFERRED]
  research/s01_3_identity_probe.py → backend/app/identity/crypto.py
- `test_contracts_and_shared_alias_capacity()` --uses--> `BindingPin`  [INFERRED]
  tests/test_binding_resolution_postgres.py → backend/app/model_registry/resolution.py
- `reject()` --uses--> `ResolutionRejected`  [INFERRED]
  tests/test_binding_resolution_postgres.py → backend/app/model_registry/resolution.py
- `test_deadlines_rechecked_after_actual_database_wait_and_undo_writes()` --uses--> `ExpiredFreshness`  [INFERRED]
  tests/test_account_entry_postgres.py → backend/app/identity/service.py
- `test_expired_admin_freshness_persists_after_restart_and_clock_regression()` --uses--> `ExpiredFreshness`  [INFERRED]
  tests/test_account_entry_postgres.py → backend/app/identity/service.py

## Import Cycles
- None detected.

## Communities (86 total, 18 thin omitted)

### Community 0 - "Sign-In and Registration"
Cohesion: 0.05
Nodes (44): Ledger, Observation, Permit, Pin, Channel, close_writer(), entry(), frame() (+36 more)

### Community 1 - "Account Identity Verification"
Cohesion: 0.06
Nodes (30): Invalid, DenseSpace, SparseSpace, _address_allowed(), Audience, AudienceCredential, EgressApproval, _resolve() (+22 more)

### Community 2 - "Endpoint Dialog and State"
Cohesion: 0.07
Nodes (58): account(), AdminCommand, adminDetail(), AdminPage, adminUser(), AuditEvent, avatarColors, avatarIcons (+50 more)

### Community 3 - "Credential Encoding and Entry"
Cohesion: 0.10
Nodes (40): EgressConnector, Forwarding, Traffic, answer(), attempt(), dns(), observed(), run() (+32 more)

### Community 4 - "Application Configuration and Migrations"
Cohesion: 0.11
Nodes (36): AdapterManifest, _arguments_text(), _array(), _chat_payload(), _chat_result(), _chat_stream(), _check_request(), _dense_result() (+28 more)

### Community 5 - "Admin User Registry"
Cohesion: 0.08
Nodes (33): create_app(), lifespan(), readyz(), IncompatibleSchema, main(), MigrationBusy, UnversionedDatabase, upgrade() (+25 more)

### Community 6 - "Identity and Recovery Tests"
Cohesion: 0.10
Nodes (41): Person, Team, TeamChange, AdminTeams(), close(), refresh(), auditLabel, CommandRow() (+33 more)

### Community 7 - "Direct Egress Connector"
Cohesion: 0.06
Nodes (34): mount(), bounds, RegistrySplit(), useRegistryDetails(), en, initializeLocale(), Language, readPreference() (+26 more)

### Community 8 - "Admin API Client"
Cohesion: 0.15
Nodes (38): api_health_ok(), check_port(), check_ports(), compose(), compose_snapshot(), compose_up(), container_labels(), db_upgrade() (+30 more)

### Community 9 - "Egress Authorization and Credentials"
Cohesion: 0.10
Nodes (39): allow_audit(), change(), end(), fail_audit(), test_existing_account_first_audit_does_not_conflict_with_installation_fence(), run(), test_invite_policy_atomic_role_team_and_canonical_collision(), test_operator_recovery_and_offline_admin_repair_rollback_receipts_and_restart() (+31 more)

### Community 10 - "Admin Binding Resolution"
Cohesion: 0.08
Nodes (31): useSecretForm(), LinkKind, LinkRecord, LinkState, linkStates, EndpointDialog(), field(), mark() (+23 more)

### Community 11 - "Admin User Service"
Cohesion: 0.10
Nodes (12): checked_directory(), Unavailable, diagnostic(), main(), repair_input(), Denied, ExpiredFreshness, ExpiredProof (+4 more)

### Community 12 - "Application Routing and Identity"
Cohesion: 0.14
Nodes (38): account(), account_id(), activity(), admin_command(), admin_detail(), admin_invitations(), admin_receipt(), admin_recovery() (+30 more)

### Community 13 - "Frontend Bootstrap and Preferences"
Cohesion: 0.09
Nodes (28): dispose(), transaction(), test_concurrent_canonical_key_inserts(), probe(), waiter(), test_conditional_claim_order(), probe(), waiter() (+20 more)

### Community 14 - "Model Binding Configuration"
Cohesion: 0.08
Nodes (34): Binding, BindingSettings, BindingValues, ConfigPage, ModelAdapter, ModelOperation, modelOperations, RegisteredModel (+26 more)

### Community 15 - "Model Adapter Streaming"
Cohesion: 0.10
Nodes (12): CredentialRef, Custody, CustodyError, Envelope, load_key(), OperatorKeys, credential_edit(), EndpointChanged (+4 more)

### Community 16 - "Credential Encryption and Custody"
Cohesion: 0.07
Nodes (23): Axis, target(), test_a_real_native_verify_keeps_slot_after_request_cancellation(), test_account_body_is_handed_off_while_authority_is_locked(), test_account_response_denied_if_logout_wins_before_handoff(), test_bootstrap_expiry_is_checked_after_observed_lock_wait(), test_bootstrap_partial_authority_quarantines_operator_and_setup(), test_bootstrap_rollback_and_missing_marker_fail_closed() (+15 more)

### Community 17 - "Development Lifecycle Tests"
Cohesion: 0.12
Nodes (36): Candidate, ChatComplete, ChatRequest, ChatResult, ContractValue, DenseRequest, DenseResult, DenseSpaceSettings (+28 more)

### Community 18 - "Endpoint Workspace"
Cohesion: 0.11
Nodes (33): registration(), team(), test_invite_freshness_binding_revocation_and_authority_loss(), run(), test_unarmed_entry_refuses_before_native_work(), run(), history(), invite() (+25 more)

### Community 19 - "Identity Database Migrations"
Cohesion: 0.17
Nodes (34): key(), ordinary(), sign_in(), run(), test_link_admin_guards_input_roles_origin_csrf_and_freshness(), run(), test_each_team_route_checks_current_role_transport_and_input(), run() (+26 more)

### Community 20 - "Admin Team Management"
Cohesion: 0.06
Nodes (9): test_compose_ownership_accepts_only_exact_files_in_same_checkout(), test_dev_up_refreshes_only_the_backend_after_postgres_target_changes(), test_disposable_postgres_provisioning_failure_hides_credential_sql(), test_frontend_recovery_rejects_a_foreign_listener(), test_interrupt_before_process_is_recorded_terminates_the_spawned_child(), test_local_preview_requires_an_owned_loopback_listener(), test_postgres_target_rejects_mismatched_runtime_attachments(), test_retargeted_compose_alias_cannot_authorize_operations_from_another_checkout() (+1 more)

### Community 21 - "Model Adapter Contracts"
Cohesion: 0.11
Nodes (31): password_bytes(), test_production_profile_operator_repair_excludes_second_operator_and_browser(), run(), delay(), delay(), arm(), setup_fields(), sql() (+23 more)

### Community 22 - "Test Service Compose Configuration"
Cohesion: 0.18
Nodes (27): invoke(), Body, chat_reply(), reply(), run(), test_auth_mode_and_key_mismatch_never_sends(), test_body_event_byte_and_event_count_limits(), test_cancel_before_headers_and_concurrent_reuse() (+19 more)

### Community 23 - "Development Lifecycle Management"
Cohesion: 0.15
Nodes (32): ChangePasswordForm(), submit(), checkNewPassword(), clearFields(), focusField(), NewPasswordFields(), RedeemForm(), submit() (+24 more)

### Community 24 - "Admin Command Dispatch"
Cohesion: 0.08
Nodes (28): AdminDetail, AdminSearch, AdminUser, Role, AdminProps, AdminUsers(), closeCommand(), completeCommand() (+20 more)

### Community 25 - "Model Operation Contracts"
Cohesion: 0.19
Nodes (31): AdminCandidate, BindingResolver, Rejection, registered(), reject(), restart(), test_concurrent_commits_and_rollback_produce_whole_pins(), run() (+23 more)

### Community 27 - "Development CLI Commands"
Cohesion: 0.19
Nodes (4): ClockTick, Identity, IssuedSession, run()

### Community 28 - "Health and Runtime Configuration Tests"
Cohesion: 0.12
Nodes (28): AccountRoute(), AdminRoute(), createRouter(), Entry(), Missing(), PasswordRoute(), Protected(), Root() (+20 more)

### Community 29 - "Account Profile and Preferences"
Cohesion: 0.08
Nodes (33): dependencies, i18next@27.2.12, @mantine/core@9.9.1, @mantine/hooks@9.9.1, react@19.3.1, react-dom@19.3.1, react-i18next@18.0.3, react-resizable-panels@4.27.3 (+25 more)

### Community 30 - "Native Operation Budgeting"
Cohesion: 0.11
Nodes (24): AccountContext, AccountPage(), PreferencesPage(), Account, Profile, equal(), ProfileForm(), edit() (+16 more)

### Community 31 - "PostgreSQL Lifecycle Probes"
Cohesion: 0.09
Nodes (15): load_managed_postgres(), PostgresConfigurationError, PostgresConnectionError, PostgresSettings, open_connection(), managed_environment(), test_connection_cancellation_propagates_without_driver_frames(), scenario() (+7 more)

### Community 32 - "Identity Credential Primitives"
Cohesion: 0.06
Nodes (31): name, name, name, name, name, restart, volumes, name (+23 more)

### Community 33 - "PostgreSQL Connection Settings"
Cohesion: 0.17
Nodes (26): request(), change(), create(), detail(), order_writes(), hold(), hold_fence(), hold_first() (+18 more)

### Community 34 - "Bounded HTTP Response Streaming"
Cohesion: 0.13
Nodes (14): admit_phc(), decode_bearer(), login_key(), opaque_hash(), read_shard(), require(), tail(), verify_blocklist() (+6 more)

### Community 35 - "Frontend Package Configuration"
Cohesion: 0.09
Nodes (20): AccountResponse, canonical_login(), valid_token(), Session, BadTransport, test_account_body_is_not_sent_if_synchronous_handoff_runs_late(), scenario(), observe() (+12 more)

### Community 36 - "Model Response Adapters"
Cohesion: 0.14
Nodes (5): AccountEntry, eligible(), EntryProof, reserve(), Throttled

### Community 37 - "Account and Admin API"
Cohesion: 0.12
Nodes (21): AuthMode, authModes, Endpoint, EndpointChange, Pool, PoolChange, PoolCursor, authLabel (+13 more)

### Community 38 - "Browser Admin Workflow Tests"
Cohesion: 0.15
Nodes (10): AdminUsers, projection(), history(), page(), receipt(), reconciliation(), record(), recovery_targets() (+2 more)

### Community 39 - "Application Startup and Readiness"
Cohesion: 0.11
Nodes (18): digest(), new_token(), test_expired_admin_freshness_persists_after_restart_and_clock_regression(), run(), regressed(), test_expired_open_proof_is_cheap_and_never_resurrects(), run(), test_invalid_proof_and_admitted_consumption_have_separate_budgets() (+10 more)

### Community 40 - "Browser Smoke and Workbench Tests"
Cohesion: 0.12
Nodes (9): NativeBudget, NativeSlot, work(), test_failed_submission_never_uses_or_closes_the_released_permit(), scenario(), fail_start(), test_first_thread_failure_retains_no_inputs_and_bounds_repeated_submits(), scenario() (+1 more)

### Community 41 - "TypeScript Compiler Configuration"
Cohesion: 0.13
Nodes (11): AccountChanged, LastAdministrator, search_spec(), UnknownAccount, IneligibleMember, safe_text(), team_name(), TeamChanged (+3 more)

### Community 42 - "PostgreSQL Identity Probe"
Cohesion: 0.16
Nodes (13): Lifetimes, BrowserPolicy, canonical_ip(), origin_parts(), test_only_trusted_peer_can_assert_https_and_source(), factory(), __call__(), settings() (+5 more)

### Community 43 - "Test Data Volumes"
Cohesion: 0.11
Nodes (4): _Body, _check_deadline(), _DirectTransport, _Socket

### Community 44 - "Database Transactions and Concurrency"
Cohesion: 0.27
Nodes (8): verifyAdminTeams(), choose(), skipToEntry(), button(), verifyEndpoints(), measure(), styleHeight(), verifyProfile()

### Community 45 - "Account Response Handoff"
Cohesion: 0.23
Nodes (16): dev_processes_healthy(), frontend_is_live(), identity_matches(), owned_group_members(), owns_frontend_listener(), proc_identity(), process_health(), reconcile_process_identity() (+8 more)

### Community 46 - "Compose Configuration Validation"
Cohesion: 0.15
Nodes (13): test_deadlines_rechecked_after_actual_database_wait_and_undo_writes(), run(), test_invite_concurrent_claim_and_expiry_after_proof_lock(), run(), test_post_wait_expiry_persists_the_exact_observation_across_restart(), run(), invited_admin(), run() (+5 more)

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
Cohesion: 0.24
Nodes (11): assert_build_context_exclusions(), assert_project(), assert_separation(), check(), effective_config(), host_memory_bytes(), main(), report_memory_budget() (+3 more)

### Community 51 - "Development Compose Configuration"
Cohesion: 0.26
Nodes (13): command(), create_probe_role(), drop_probe_role(), local_psql(), postgres_address(), prove(), _prove(), remove_orphan_probe_roles() (+5 more)

### Community 52 - "Container Resource Budgets"
Cohesion: 0.23
Nodes (6): approved_phc(), verify(), verify_and_hash(), operate(), test_bad_phc_dispatches_only_common_dummy(), repair()

### Community 53 - "ArcadeDB Deployment Configuration"
Cohesion: 0.14
Nodes (14): cap_add, environment, image, restart, ulimits, volumes, CLICKHOUSE_DB, CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT (+6 more)

### Community 54 - "Browser Probe Utilities"
Cohesion: 0.18
Nodes (4): verifyAdminUsers(), focused(), size(), verifyUsersWorkbench()

### Community 55 - "Model Provider Experiment"
Cohesion: 0.17
Nodes (11): internal, name, networks, default, services, valkey, command, image (+3 more)

### Community 56 - "Account Entry Browser Tests"
Cohesion: 0.27
Nodes (12): limits, limits, cpus, memory, limits, limits, limits, x-resources (+4 more)

### Community 57 - "Model Binding Browser Tests"
Cohesion: 0.18
Nodes (11): deploy, environment, image, restart, volumes, deploy, resources, ARCADEDB_SETTINGS (+3 more)

### Community 58 - "Vite Identity Route Configuration"
Cohesion: 0.20
Nodes (7): entry, call(), child, evaluate(), input, last, waiters

### Community 61 - "Strict JSON Schema Validation"
Cohesion: 0.49
Nodes (8): btn(), chooseReference(), detailButton(), editButton(), verifyModels(), add(), pickPool(), register()

### Community 62 - "Streaming Frame Lifecycle Tests"
Cohesion: 0.20
Nodes (4): guardIdentityRequests(), identityRoutes, modelConfigRoute, singularIdentityHeaders

### Community 64 - "PostgreSQL Container Configuration"
Cohesion: 0.56
Nodes (9): healthcheck, healthcheck, interval, retries, start_period, test, timeout, healthcheck (+1 more)

### Community 65 - "Frontend Build and Test Scripts"
Cohesion: 0.25
Nodes (8): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, environment, image, restart, volumes, postgres

### Community 66 - "Account Session Handoff"
Cohesion: 0.25
Nodes (8): scripts, build, dev, dev:test, preview, test:config, test:e2e, test:layout

### Community 67 - "Browser Extension Manifest"
Cohesion: 0.29
Nodes (4): handoff(), failure(), projection(), snapshot()

### Community 69 - "Identity Response Headers"
Cohesion: 0.29
Nodes (3): isolated(), pki(), safe_dials()

### Community 70 - "Admin Detail API"
Cohesion: 0.40
Nodes (3): fields(), read_json(), header()

### Community 71 - "Admin Team UI Actions"
Cohesion: 0.33
Nodes (5): background, service_worker, manifest_version, name, version

### Community 72 - "Admin User UI Actions"
Cohesion: 0.47
Nodes (4): drop_test_postgres_profile(), isolated_postgres(), provision_test_postgres(), test_postgres_sql()

## Knowledge Gaps
- **1 isolated node(s):** `ks-rag-platform-backend`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 577 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **18 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AccountEntry` connect `Model Response Adapters` to `PostgreSQL Connection Settings`, `Account Identity Verification`, `Admin User Registry`, `Browser Admin Workflow Tests`, `Application Startup and Readiness`, `TypeScript Compiler Configuration`, `Egress Authorization and Credentials`, `Admin User Service`, `Credential Encryption and Custody`, `Endpoint Workspace`, `Identity Database Migrations`, `Container Resource Budgets`, `Model Operation Contracts`, `Development CLI Commands`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `client()` (e.g. with `main()` and `scenario()`) actually correct?**
  _`client()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **What connects `ks-rag-platform-backend` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `Sign-In and Registration` be split into smaller, more focused modules?**
  _Cohesion score 0.052782558806655194 - nodes in this community are weakly interconnected._
- **Why does `sql()` connect `Model Adapter Contracts` to `PostgreSQL Connection Settings`, `Admin User Registry`, `Application Startup and Readiness`, `Egress Authorization and Credentials`, `PostgreSQL Identity Probe`, `Compose Configuration Validation`, `Credential Encryption and Custody`, `Endpoint Workspace`, `Identity Database Migrations`, `Model Operation Contracts`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Should `Account Identity Verification` be split into smaller, more focused modules?**
  _Cohesion score 0.06490384615384616 - nodes in this community are weakly interconnected._
- **Why does `transaction()` connect `Frontend Bootstrap and Preferences` to `Sign-In and Registration`, `Admin User Registry`, `Admin User Service`, `Credential Encryption and Custody`, `Development CLI Commands`, `PostgreSQL Lifecycle Probes`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._