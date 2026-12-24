# Contributing to TradeShock

Thank you for contributing to TradeShock! We use **OpenSpec** for spec-driven development and **trunk-based development** with short-lived feature branches.

## Workflow
1. Fork or create a short-lived branch off `main`.
2. For new capabilities, breaking API/schema changes, or architectural shifts, create an OpenSpec proposal under `openspec/changes/<change-id>/` and validate it strictly:
   ```bash
   openspec validate <change-id> --strict
   ```
3. Follow **Conventional Commits** (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:`).
4. Run all quality gates before opening a PR:
   ```bash
   uv run ruff check packages apps/api/src ml tests
   uv run mypy packages apps/api/src ml
   uv run pytest --cov
   pnpm format:check
   pnpm lint:web
   pnpm typecheck:web
   pnpm test:web
   pnpm build:web
   openspec validate --strict --all
   ```
5. Never commit `.env` files, secrets, or hardcoded LLM model names.
6. Label any synthetic datasets or ML evaluations explicitly as `synthetic_validation_only`.
