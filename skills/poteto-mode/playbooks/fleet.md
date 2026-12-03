### Fleet

**You own the matrix. One change, verified on every platform it must run on, by sessions that live there.**

Fleet runs in both lanes. In `cloud-native`, each platform is a cloud child VM as before. In `local-full`, the matrix is what this machine can honestly provide: macOS native, plus Linux lanes in Docker containers (probe `docker info` first). Windows is a physical coverage gap — state it in the report, never pretend coverage. If Docker is absent or not running, degrade to macOS-only and name the gap.

1. **Define the matrix.** Name each target platform or outpost pool the org has registered. Omit a platform only for a lane that should inherit the default cloud environment.
2. **Fan out one verifier per platform.** In `cloud-native`, use direct `devin_session_create` — each verifier spends real quota, so get explicit user approval of the mode first or stay inside the pre-approved `pstack-models.md` envelope, per the cost-approval rule. In `local-full`: the macOS lane is a `run_subagent` worker in its own worktree; each Linux lane is a Docker container running the verification command non-interactively (mount the checkout read-only or copy it in, install deps inside, never share state between lanes; on macOS bind-mount workspace paths, not `/tmp` — Docker Desktop file sharing does not cover it, verified). Use the same prompt text or command spec and the exact ref or patch so every lane checks the same thing.
3. **Collect and compare.** Read each settled child through the lane that created it: `devin_session_interact` in cloud, `read_subagent` for the macOS lane, container exit code plus captured output for Docker lanes. A platform-specific failure is a finding on that platform, not a reason to rerun the fleet. A failure on every lane is a bug in the change.
4. **Iterate per platform.** Fix, then rerun only failed lanes. Resume cloud children when their checkout state matters; respawn local lanes fresh with the prior report and patch.
5. **Scale deliberately.** For five or more lanes in cloud, use a dynamic workflow. Locally, fan-out is bounded by machine resources — keep the matrix honest and small rather than pretending parity with a cloud fleet.

**Reply:** the lane, the matrix, each platform's verdict, any platform-specific findings, and what remains unverified.
