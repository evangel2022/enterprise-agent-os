# Architecture Decision Records

| ADR                                                 | Title                                           | Status                                              |
| --------------------------------------------------- | ----------------------------------------------- | --------------------------------------------------- |
| [0001](0001-monorepo-boundaries.md)                 | Monorepo boundaries and deployable API wrapper  | Accepted                                            |
| [0002](0002-frontend-baseline-and-design-system.md) | Frontend versions, Tailwind, and design system  | Accepted                                            |
| [0003](0003-api-contract-and-health.md)             | FastAPI foundation, envelopes, and health       | Accepted                                            |
| [0004](0004-read-only-seed-inventory.md)            | Read-only seed inventory                        | Superseded for the persistent registry stage        |
| [0005](0005-tenancy-rls-and-deferred-auth.md)       | Tenancy schema, reserved RLS, deferred auth     | Superseded by ADR-0008 for current runtime behavior |
| [0006](0006-real-stack-testing.md)                  | Real-stack testing and evidence                 | Accepted                                            |
| [0007](0007-oidc-identity.md)                       | OIDC identity with Keycloak                     | Accepted                                            |
| [0008](0008-tenant-isolation-and-rls.md)            | Tenant isolation, DB roles, and RLS             | Accepted — Stage 4 implemented                      |
| [0009](0009-persistent-agent-registry.md)           | Persistent tenant-scoped Agent registry         | Accepted — Stage 5.7 docs                           |
| [0010](0010-membership-resolver.md)                 | Membership Resolver                             | Accepted — Stage 4.3                                |
| [0011](0011-rbac.md)                                | RBAC role model and permission registry         | Accepted — Stage 4.5                                |
| [0012](0012-membership-lifecycle.md)                | Membership lifecycle                            | Accepted — Stage 4.1/4.2                            |
| [0013](0013-tenant-selection.md)                    | Tenant selection and request context            | Accepted — Stage 4.3/4.4; discovery Stage 6.0       |
| [0014](0014-runtime-credential-separation.md)       | API runtime and migration credential separation | Accepted — Stage 6.0                                |
| [0015](0015-python-313-security-exception.md)       | Python 3.13.17 migration security exception     | Accepted — expires 2026-12-31                       |
| [0016](0016-postgresql-test-harness.md)             | Isolated PostgreSQL test harness                | Accepted — F1 implementation                        |

ADR-0004/0005 are historical Phase 1-A records. Current tenant/runtime decisions are defined by
ADR-0008 and ADR-0010–0013. Historical reports and audits remain historical evidence and are not
rewritten to imply that later controls existed at the time.
