# ADR-0002: Frontend versions, Tailwind integration, and design system

- **Status:** Accepted
- **Date:** 2026-11-05
- **Phase:** 1-A

## Context

The requirement asks for React 19, Tailwind CSS 4, Vite, shadcn/ui, Radix, React Router 7, and a
specific set of supporting libraries without prescribed minor versions. Moving dependencies were
available (TypeScript 7, ESLint 10, Vite 8.3, Vitest 5, Tailwind 4.3), but not all peers were
mutually compatible:

- `typescript-eslint` at the available version supports TypeScript `<6.0.0`, not TypeScript 7.
- `eslint-plugin-react-hooks` 7.0.1 supports ESLint up to 9, not ESLint 10.
- `@tailwindcss/vite` 4.2.1 does not declare Vite 8 support.
- The reference project provided a known-working React 19 / Vite 8 / TypeScript 5.9 combination.

## Decision

Use the verified baseline rather than the newest major everywhere:

- React 19.2.4, Vite 8.0.0, `@vitejs/plugin-react` 6.0.0, TypeScript 5.9.3.
- Tailwind CSS 4.2.1 via `@tailwindcss/postcss` 4.2.1 and Autoprefixer.
- ESLint 9.39.4 and typescript-eslint 8.56.1.
- Vitest 4.1.2.
- shadcn/ui patterns implemented as owned source using Radix primitives. This avoids an opaque CLI
  coupling and keeps all components type-checked in the shared `@eaos/ui` package.
- Design tokens are declared with Tailwind 4 `@theme`; shared sources are included with `@source`.
- Radix supplies dialog, tabs, tooltip, separator, and slot behavior. Native form controls are used
  where they are simpler and more accessible.

All versions are exact in `package.json` and frozen in `pnpm-lock.yaml`. The actual toolchain was
installed and verified.

## Consequences

**Positive**

- No incompatible peer combination.
- Shared primitives are independently testable and reusable.
- Keyboard/focus behavior benefits from Radix implementation, not custom approximations.
- Route splitting keeps the initial bundle under the warning threshold.

**Negative**

- The baseline is not the absolute latest patch set for every package.
- Upgrading to TypeScript 7/ESLint 10 requires a coordinated future-compatibility pass.
- shadcn source is owned and must be maintained rather than regenerated blindly.

## Alternatives considered

- Latest major versions: rejected after peer-dependency checks.
- Tailwind Vite plugin: rejected because its verified version lacks Vite 8 peer support.
- A dark "AI" dashboard aesthetic: rejected by the product design requirements.
