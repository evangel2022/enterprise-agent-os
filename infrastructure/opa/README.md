# Local OPA mount

Phase 1-A mounts this directory read-only into the local OPA container so its `/health` endpoint can
participate in real API readiness checks.

There are intentionally **no policies** here. Policy authoring, bundle management, decision logging,
and policy bindings are Phase 1-B work and are not exposed by the Console or API.
