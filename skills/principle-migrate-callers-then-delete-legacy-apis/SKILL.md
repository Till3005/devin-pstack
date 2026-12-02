---
name: principle-migrate-callers-then-delete-legacy-apis
description: "Apply when introducing a new internal API while old callers still exist. Migrate callers and delete the old API in the same wave instead of preserving compatibility layers."
---

# Migrate Callers Then Delete Legacy APIs

When a new internal API replaces an old one, migrate every caller and delete the old API in the same wave. A compatibility layer is not a migration — it is the old API living on under a new name, and every caller it keeps is a caller that never moves.

- Migrate callers first, delete second, in one wave or a fast sequence of verified steps. Do not leave the gap open long enough for new callers to appear on the legacy API.
- Update tests to assert the new contract, and delete tests that only protect pre-refactor implementation details
- A caller that cannot migrate is information about the new API's shape. Fix the shape, or keep the caller on the old path deliberately and say why — never silently.

**When this applies:**
- No external users depend on backward compatibility
- The project can absorb coordinated breaking changes
- The new API is part of a simplification or refactor initiative
