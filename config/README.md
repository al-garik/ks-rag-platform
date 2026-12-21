# Optional local endpoint bootstrap format

See [endpoint policy](../docs/16-TEST-ENDPOINTS.md). The disabled JSON example is a legacy seed/interchange shape, not application configuration. Existing deployments use the PostgreSQL registry and preserve their saved endpoints. No automatic import, second runtime source or dependency on an engineering provider. Keep all real URLs, aliases as configured, and credentials out of Git and build contexts; use only the trusted loader/custody path. R3 will implement an explicit one-time import only if a real workflow needs it.
