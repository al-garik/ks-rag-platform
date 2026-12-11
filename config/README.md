# Local test endpoint setup

See ../docs/16-TEST-ENDPOINTS.md. Copy the example JSON to model-endpoints.local.json, fill in URLs/model IDs/capabilities/limits, change enabled only for ready entries, and place secret values in model-endpoints.local.env using the variable names referenced by the JSON. Load that file into the application process environment through a trusted loader; do not print secret values. Example entries are deliberately disabled. No importer exists yet; Phase 1 implements explicit validated import into PostgreSQL. Keep this configuration separate from ~/.codex/config.toml and LITELLM_API_KEY. Never commit real endpoints or credentials. All example port numbers refer to remote inference servers, not local app port allocations.

Endpoints and keys are correct, but correctness of the completed json is question - anyway it is enough info to start using the endpoints in the app for test and prod
