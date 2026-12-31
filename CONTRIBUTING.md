# Contributing to ASTRA

Changes should be understandable, reviewable, tested, and aligned with the project's astronomy and space-science scope.

## Before opening a pull request

1. Check existing issues and pull requests.
2. Keep each change focused; avoid combining unrelated refactors and features.
3. Read docs/architecture.md before changing module boundaries or API contracts.
4. Never commit credentials, generated vector stores, local databases, or personal data.

## Development

Follow the root README setup instructions. Run the application from the repository root so Python imports and static paths resolve consistently.

Use descriptive branch names: feat/, fix/, docs/, chore/, or test/. Use concise, imperative commit messages such as "Add NASA discovery timeout handling". Avoid vague messages such as "updates" or "fix stuff".

## Engineering expectations

- Keep domain logic out of route handlers where a service layer is appropriate.
- Validate external and user-controlled input.
- Keep API response shapes stable and documented.
- Handle upstream failures explicitly; never expose secrets in errors.
- Add or update automated tests for changed behavior.
- Preserve existing behavior unless the pull request explicitly changes it.
- Keep API calls in the frontend adapter where practical.
- Avoid adding frontend tooling or dependencies without documenting the reason.
- Test affected browser flows and user-visible error states.

## Local checks

    python -m pytest -q
    python -m compileall -q app tests
    node --check frontend-claude/ASTRA_NASA_frontend/api.js
    node --check frontend-claude/ASTRA_NASA_frontend/app.js
    node --check frontend-claude/ASTRA_NASA_frontend/astra-scene.js

## Pull request requirements

Include the problem, rationale, implementation summary, tests and exact commands run, screenshots for UI changes, known limitations, migration requirements, and deployment impact.

Do not claim a test passed unless it was actually run. A successful build or preview deployment alone does not establish production readiness.

ASTRA focuses on astronomy, astrophysics, and space science. Astrology and unsupported scientific claims are outside the project's scope.
