# Graph Report - ks-rag-platform  (2026-12-19)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 2274 nodes · 7868 edges · 85 communities (67 shown, 18 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 489 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `1d05e143`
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
- Admin User UI Actions
- Issuance Replay Protection
- Ordered Observation Utilities
- Migration Revision Fixtures
- Socket-Free Test Fixtures
- observe_ordered
- .setItem

## God Nodes (most connected - your core abstractions)
1. `rig()` - 154 edges
2. `initialized()` - 145 edges
3. `sql()` - 135 edges
4. `client()` - 117 edges
5. `post()` - 112 edges
6. `sign_in()` - 109 edges
7. `AccountEntry` - 66 edges
8. `dispatch()` - 59 edges
9. `create_app()` - 54 edges
10. `Identity` - 50 edges

## Surprising Connections (you probably didn't know these)
- `test_manifest_and_unsupported_or_unapproved_inputs_never_send()` --uses--> `DenseRequest`  [INFERRED]
  tests/test_s04_1b_adapters.py → backend/app/model_adapters/operations.py
- `reject()` --uses--> `Operation`  [INFERRED]
  tests/test_binding_resolution_postgres.py → backend/app/model_adapters/operations.py
- `test_concurrent_commits_and_rollback_produce_whole_pins()` --uses--> `Operation`  [INFERRED]
  tests/test_binding_resolution_postgres.py → backend/app/model_adapters/operations.py
- `test_contracts_and_shared_alias_capacity()` --uses--> `Operation`  [INFERRED]
  tests/test_binding_resolution_postgres.py → backend/app/model_adapters/operations.py
- `test_credential_replacement_revocation_and_process_restart()` --uses--> `Operation`  [INFERRED]
  tests/test_binding_resolution_postgres.py → backend/app/model_adapters/operations.py

## Import Cycles
- None detected.

## Communities (85 total, 18 thin omitted)

### Community 0 - "Sign-In and Registration"
Cohesion: 0.06
Nodes (88): AdapterManifest, _arguments_text(), _array(), _chat_payload(), _chat_result(), _chat_stream(), _check_request(), _dense_result() (+80 more)

### Community 1 - "Account Identity Verification"
Cohesion: 0.08
Nodes (97): Axis, allow_audit(), fail_audit(), key(), ordinary(), registration(), team(), test_expired_admin_freshness_persists_after_restart_and_clock_regression() (+89 more)

### Community 2 - "Endpoint Dialog and State"
Cohesion: 0.06
Nodes (55): account(), account_id(), AccountResponse, handoff(), activity(), admin_command(), admin_detail(), admin_invitations() (+47 more)

### Community 3 - "Credential Encoding and Entry"
Cohesion: 0.07
Nodes (50): Lifetimes, BrowserPolicy, create_app(), upgrade(), run_upgrade(), database_revisions(), migration_config(), schema_head() (+42 more)

### Community 4 - "Application Configuration and Migrations"
Cohesion: 0.06
Nodes (60): new_token(), test_unarmed_entry_refuses_before_native_work(), run(), arm(), owned_docker(), rig(), setup_fields(), test_a_real_native_verify_keeps_slot_after_request_cancellation() (+52 more)

### Community 5 - "Admin User Registry"
Cohesion: 0.06
Nodes (50): useSecretForm(), LinkKind, LinkRecord, LinkState, linkStates, newOperationId(), Pool, TeamCursor (+42 more)

### Community 6 - "Identity and Recovery Tests"
Cohesion: 0.11
Nodes (62): digest(), BindingResolver, end(), sign_in(), admin(), registered(), reject(), test_concurrent_commits_and_rollback_produce_whole_pins() (+54 more)

### Community 7 - "Direct Egress Connector"
Cohesion: 0.06
Nodes (52): AdminDetail, AdminSearch, AdminUser, Role, bounds, RegistrySplit(), AdminUsers(), closeCommand() (+44 more)

### Community 8 - "Admin API Client"
Cohesion: 0.10
Nodes (43): AudienceCredential, EgressConnector, Forwarding, Traffic, chat_reply(), answer(), attempt(), dns() (+35 more)

### Community 9 - "Egress Authorization and Credentials"
Cohesion: 0.06
Nodes (59): account(), AdminCommand, adminDetail(), AdminPage, adminUser(), AuditEvent, AuthMode, authModes (+51 more)

### Community 10 - "Admin Binding Resolution"
Cohesion: 0.10
Nodes (35): Candidate, ChatRequest, ContractValue, DenseRequest, DenseSpace, DenseSpaceSettings, Operation, RerankRequest (+27 more)

### Community 11 - "Admin User Service"
Cohesion: 0.12
Nodes (45): AccountRoute(), AdminRoute(), createRouter(), Entry(), Missing(), PasswordRoute(), Protected(), Root() (+37 more)

### Community 12 - "Application Routing and Identity"
Cohesion: 0.09
Nodes (25): AdminSession, _approval(), _credential(), GatewayDenied, authorize(), cancel(), capacity(), create() (+17 more)

### Community 13 - "Frontend Bootstrap and Preferences"
Cohesion: 0.07
Nodes (33): mount(), en, initializeLocale(), Language, readPreference(), ru, LegacyPreference, PanelBounds (+25 more)

### Community 14 - "Model Binding Configuration"
Cohesion: 0.09
Nodes (18): AccountChanged, LastAdministrator, search_spec(), UnknownAccount, InvalidProfile, Profile, ClockTick, Denied (+10 more)

### Community 15 - "Model Adapter Streaming"
Cohesion: 0.08
Nodes (34): Binding, BindingSettings, BindingValues, ConfigPage, ModelAdapter, ModelOperation, modelOperations, RegisteredModel (+26 more)

### Community 16 - "Credential Encryption and Custody"
Cohesion: 0.08
Nodes (17): main(), load_managed_postgres(), PostgresConfigurationError, PostgresConnectionError, PostgresSettings, open_connection(), managed_environment(), test_connection_cancellation_propagates_without_driver_frames() (+9 more)

### Community 17 - "Development Lifecycle Tests"
Cohesion: 0.06
Nodes (9): test_compose_ownership_accepts_only_exact_files_in_same_checkout(), test_dev_up_refreshes_only_the_backend_after_postgres_target_changes(), test_disposable_postgres_provisioning_failure_hides_credential_sql(), test_frontend_recovery_rejects_a_foreign_listener(), test_interrupt_before_process_is_recorded_terminates_the_spawned_child(), test_local_preview_requires_an_owned_loopback_listener(), test_postgres_target_rejects_mismatched_runtime_attachments(), test_retargeted_compose_alias_cannot_authorize_operations_from_another_checkout() (+1 more)

### Community 18 - "Endpoint Workspace"
Cohesion: 0.17
Nodes (33): api_health_ok(), app_environment(), check_port(), check_ports(), compose(), compose_snapshot(), compose_up(), db_upgrade() (+25 more)

### Community 19 - "Identity Database Migrations"
Cohesion: 0.07
Nodes (8): _address_allowed(), Audience, _Body, _check_deadline(), _DirectTransport, EgressApproval, _resolve(), _Socket

### Community 21 - "Model Adapter Contracts"
Cohesion: 0.17
Nodes (4): Identity, IssuedSession, Throttled, run()

### Community 22 - "Test Service Compose Configuration"
Cohesion: 0.07
Nodes (23): SignedIn(), Endpoint, EndpointChange, identity, PoolCursor, endpointsRoute, EndpointWorkspace(), close() (+15 more)

### Community 23 - "Development Lifecycle Management"
Cohesion: 0.09
Nodes (20): Session, BadTransport, canonical_ip(), load_identity_settings(), origin_parts(), request(), test_account_body_is_not_sent_if_synchronous_handoff_runs_late(), scenario() (+12 more)

### Community 24 - "Admin Command Dispatch"
Cohesion: 0.16
Nodes (25): Person, Team, TeamChange, auditLabel, CommandRow(), Members(), MenuProps, notice (+17 more)

### Community 25 - "Model Operation Contracts"
Cohesion: 0.13
Nodes (3): AccountEntry, eligible(), EntryProof

### Community 26 - "Account Entry Concurrency Tests"
Cohesion: 0.14
Nodes (6): CredentialRef, Custody, CustodyError, Envelope, load_key(), OperatorKeys

### Community 27 - "Development CLI Commands"
Cohesion: 0.11
Nodes (15): work(), admit_phc(), decode_bearer(), login_key(), opaque_hash(), read_shard(), require(), tail() (+7 more)

### Community 28 - "Health and Runtime Configuration Tests"
Cohesion: 0.06
Nodes (31): name, name, name, name, name, restart, volumes, name (+23 more)

### Community 29 - "Account Profile and Preferences"
Cohesion: 0.09
Nodes (19): test_deadlines_rechecked_after_actual_database_wait_and_undo_writes(), run(), test_existing_account_first_audit_does_not_conflict_with_installation_fence(), run(), test_invite_concurrent_claim_and_expiry_after_proof_lock(), run(), gate(), test_post_wait_expiry_persists_the_exact_observation_across_restart() (+11 more)

### Community 30 - "Native Operation Budgeting"
Cohesion: 0.12
Nodes (14): AdminUsers, projection(), history(), page(), receipt(), reconciliation(), record(), recovery_targets() (+6 more)

### Community 31 - "PostgreSQL Lifecycle Probes"
Cohesion: 0.13
Nodes (21): AccountContext, PreferencesPage(), Account, Profile, equal(), ProfileForm(), edit(), persist() (+13 more)

### Community 32 - "Identity Credential Primitives"
Cohesion: 0.11
Nodes (26): Harness, no_transaction(), receive(), rig(), test_audited_reset_after_verified_provider_stop(), run(), test_cap_reduction_drain_live_and_uncertain_across_revisions(), run() (+18 more)

### Community 33 - "PostgreSQL Connection Settings"
Cohesion: 0.11
Nodes (12): checked_directory(), NativeBudget, NativeSlot, test_failed_submission_never_uses_or_closes_the_released_permit(), scenario(), fail_start(), test_first_thread_failure_retains_no_inputs_and_bounds_repeated_submits(), scenario() (+4 more)

### Community 34 - "Bounded HTTP Response Streaming"
Cohesion: 0.20
Nodes (18): container_labels(), dev_processes_healthy(), dev_status(), frontend_is_live(), git_commit(), identity_matches(), owned_group_members(), owns_frontend_listener() (+10 more)

### Community 35 - "Frontend Package Configuration"
Cohesion: 0.16
Nodes (16): readyz(), dispose(), transaction(), schema_ready(), test_concurrent_canonical_key_inserts(), probe(), waiter(), test_conditional_claim_order() (+8 more)

### Community 36 - "Model Response Adapters"
Cohesion: 0.16
Nodes (8): Observation, Permit, Channel, close_writer(), frame(), Provider, test_provider_oracle_detects_a_second_write_on_the_same_channel(), run()

### Community 37 - "Account and Admin API"
Cohesion: 0.12
Nodes (21): devDependencies, axe-core@4.12.1, playwright-core@1.66.0, @types/react@19.3.3, @types/react-dom@19.3.0, typescript@5.9.3, vite@8.4.2, @vitejs/plugin-react@6.3.1 (+13 more)

### Community 38 - "Browser Admin Workflow Tests"
Cohesion: 0.13
Nodes (10): approved_phc(), Invalid, password_bytes(), Unavailable, valid_token(), verify(), verify_and_hash(), reserve() (+2 more)

### Community 39 - "Application Startup and Readiness"
Cohesion: 0.14
Nodes (8): base_prefix(), canonical_id(), credential_edit(), EndpointRegistry, occupied(), ModelConfiguration, ref(), pool_text()

### Community 40 - "Browser Smoke and Workbench Tests"
Cohesion: 0.27
Nodes (8): verifyAdminTeams(), choose(), skipToEntry(), button(), verifyEndpoints(), measure(), styleHeight(), verifyProfile()

### Community 41 - "TypeScript Compiler Configuration"
Cohesion: 0.18
Nodes (14): flip(), Interrupted, postgres_tool(), provision(), read(), require_value(), restart(), rotate() (+6 more)

### Community 42 - "PostgreSQL Identity Probe"
Cohesion: 0.12
Nodes (7): assertInfrastructure(), verifyPools(), input, messages, protocol, username, viewports

### Community 43 - "Test Data Volumes"
Cohesion: 0.11
Nodes (17): compilerOptions, esModuleInterop, forceConsistentCasingInFileNames, isolatedModules, jsx, lib, module, moduleResolution (+9 more)

### Community 44 - "Database Transactions and Concurrency"
Cohesion: 0.24
Nodes (13): command(), create_probe_role(), drop_probe_role(), local_psql(), postgres_address(), prove(), _prove(), remove_orphan_probe_roles() (+5 more)

### Community 45 - "Account Response Handoff"
Cohesion: 0.12
Nodes (17): name, name, name, name, name, name, name, name (+9 more)

### Community 46 - "Compose Configuration Validation"
Cohesion: 0.21
Nodes (3): Ledger, Pin, work()

### Community 47 - "Service Resource Limits"
Cohesion: 0.17
Nodes (4): UnresolvedAttempt, RevisionRef, Fixture, Sender

### Community 48 - "PostgreSQL Migration CLI"
Cohesion: 0.19
Nodes (7): entry(), until(), Worker, test_crash_after_authorization_before_write_requires_verified_reset(), run(), test_duplicate_submission_receipt_restart_and_intent_conflict(), run()

### Community 49 - "Admin User Workbench Tests"
Cohesion: 0.15
Nodes (3): IncompatibleSchema, MigrationBusy, UnversionedDatabase

### Community 50 - "Request and Origin Validation"
Cohesion: 0.19
Nodes (9): settings(), drop_test_postgres_profile(), ensure_service_env(), isolated_postgres(), lifecycle_lock(), provision_test_postgres(), start_process(), test_postgres_sql() (+1 more)

### Community 51 - "Development Compose Configuration"
Cohesion: 0.29
Nodes (9): assert_build_context_exclusions(), assert_project(), assert_separation(), check(), effective_config(), host_memory_bytes(), main(), report_memory_budget() (+1 more)

### Community 52 - "Container Resource Budgets"
Cohesion: 0.14
Nodes (14): cap_add, environment, image, restart, ulimits, volumes, CLICKHOUSE_DB, CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT (+6 more)

### Community 53 - "ArcadeDB Deployment Configuration"
Cohesion: 0.18
Nodes (4): verifyAdminUsers(), focused(), size(), verifyUsersWorkbench()

### Community 54 - "Browser Probe Utilities"
Cohesion: 0.17
Nodes (11): internal, name, networks, default, services, valkey, command, image (+3 more)

### Community 55 - "Model Provider Experiment"
Cohesion: 0.27
Nodes (12): limits, limits, cpus, memory, limits, limits, limits, x-resources (+4 more)

### Community 56 - "Account Entry Browser Tests"
Cohesion: 0.18
Nodes (11): deploy, environment, image, restart, volumes, deploy, resources, ARCADEDB_SETTINGS (+3 more)

### Community 57 - "Model Binding Browser Tests"
Cohesion: 0.20
Nodes (7): entry, call(), child, evaluate(), input, last, waiters

### Community 59 - "Disposable PostgreSQL Test Setup"
Cohesion: 0.33
Nodes (5): canonical_login(), diagnostic(), main(), operate(), repair_input()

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

### Community 68 - "Identity Service Test Factory"
Cohesion: 0.29
Nodes (3): isolated(), pki(), safe_dials()

### Community 69 - "Identity Response Headers"
Cohesion: 0.33
Nodes (5): background, service_worker, manifest_version, name, version

### Community 70 - "Admin Detail API"
Cohesion: 0.60
Nodes (5): perform(), attempt(), fence(), park(), _receipt()

### Community 73 - "Issuance Replay Protection"
Cohesion: 0.83
Nodes (4): order_writes(), hold(), hold_fence(), hold_first()

## Knowledge Gaps
- **1 isolated node(s):** `ks-rag-platform-backend`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 598 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **18 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AccountEntry` connect `Model Operation Contracts` to `Account Identity Verification`, `PostgreSQL Connection Settings`, `Credential Encoding and Entry`, `Admin Binding Resolution`, `Model Binding Configuration`, `Credential Encryption and Custody`, `Model Adapter Contracts`, `Account Entry Concurrency Tests`, `Disposable PostgreSQL Test Setup`, `Native Operation Budgeting`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `client()` (e.g. with `main()` and `scenario()`) actually correct?**
  _`client()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **What connects `ks-rag-platform-backend` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `Sign-In and Registration` be split into smaller, more focused modules?**
  _Cohesion score 0.060242569638811146 - nodes in this community are weakly interconnected._
- **Why does `initialized()` connect `Account Identity Verification` to `PostgreSQL Connection Settings`, `Credential Encoding and Entry`, `Application Configuration and Migrations`, `Identity and Recovery Tests`, `Account Profile and Preferences`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._
- **Should `Account Identity Verification` be split into smaller, more focused modules?**
  _Cohesion score 0.08095952023988005 - nodes in this community are weakly interconnected._
- **Why does `rig()` connect `Application Configuration and Migrations` to `Account Identity Verification`, `PostgreSQL Connection Settings`, `Credential Encoding and Entry`, `Identity and Recovery Tests`, `Account Profile and Preferences`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._