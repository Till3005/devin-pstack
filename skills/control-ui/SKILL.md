---
name: control-ui
description: Drive and verify a real UI — browser, Electron, or web app — as a user would. Use when verifying UI changes, reproducing UI bugs, or proving a user-facing flow works, not just that code compiles.
---

# Control UI

A claim about UI behavior is unverified until someone drives the interface. Prefer evidence gathered by driving the app, in this order:

1. **Devin's testing agent** — for end-to-end flows, hand off: it owns dev servers, login, and produces an annotated recording plus assertions. Give it the exact behavior to verify and the starting state. Its availability is mode-dependent in cloud — present in `fusion` and free sessions, absent from the `lite` surface — so confirm it exists before handing off.
2. **The `browser_tab` family** — for a focused check you can do faster yourself: open the app in the running Chrome, use `inspect`/`query`/`act` accessibility actions first, `eval` for DOM/CSS assertions when layout or computed style is the claim, screenshots for visual assertions only. `browser_tab` is the local/Desktop surface and is absent from the verified cloud catalog; cloud sessions carry `browser_console`, `browser_preview`, and `computer` instead.
3. **Playwright fallback** — when no Devin browser surface exists, drive the app with Playwright (or an equivalent driver) against real Chromium instead. A script that loads the page, runs the flow, and asserts the outcome is real evidence; the verification philosophy is unchanged.

Rules:

- Drive the real surface. A green build, passing unit test, or code read is not a UI verdict.
- Probe before committing to a lane: a tool's presence in your manifest is not capability — delegates and child sessions can lack the Desktop browser surface entirely. A cheap call like `browser_tab` `tabs` (`browser_console` or `browser_preview` in a cloud session) confirms the lane works before you build on it.
- State the precondition before the assertion ("with sidebar expanded, the toggle collapses it").
- Check the failure lanes too: empty state, error toast, loading, narrow viewport.
- If you cannot drive it (missing login, external service), say exactly what is unverified instead of implying it passed.
