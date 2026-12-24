# web-shell Specification

## Purpose
TBD - created by archiving change add-foundation-scaffold. Update Purpose after archive.
## Requirements
### Requirement: Strict TypeScript Next.js Application Shell
The `apps/web` application SHALL use Next.js (App Router) with TypeScript strict mode (`tsc --noEmit`, no `any`), ESLint, Prettier, Vitest, and Playwright smoke tests, validating its public environment configuration before rendering API requests.

#### Scenario: Web app builds and passes static checks
- **WHEN** a developer runs linting, formatting check, type-checking, Vitest, and production build inside `apps/web`
- **THEN** all checks pass without `any` types or type errors

### Requirement: Typed Backend Integration Without Hardcoded Demo Data
The web shell SHALL consume the FastAPI backend through a typed API client aligned with the OpenAPI contract, displaying real API readiness status and session authentication state with zero hardcoded demo business metrics.

#### Scenario: Unauthenticated user sees sign-in flow and live backend status
- **WHEN** an unauthenticated user loads the web shell
- **THEN** the interface presents a working sign-in form and fetches real status from `/api/v1/health/ready`
- **AND** when the API is unavailable, the UI displays an explicit error state rather than fabricated healthy metrics

#### Scenario: Authenticated user sees tenant-scoped session context
- **WHEN** a user signs in with valid credentials
- **THEN** the UI displays the authenticated user's real email, tenant name, and role returned by the API, along with a working sign-out action

