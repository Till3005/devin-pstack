### Fleet

**You own the matrix. One change, verified on every platform it must run on, by sessions that live there.**

Fleet is a cloud-only capability. Cross-platform VM isolation requires `cloud-native` or `cloud-via-mcp`. A local Desktop session without the connected `devin-cloud` MCP server cannot provide this lane. Stop with the execution router's `blocked` contract before spawning anything.

1. **Define the matrix.** Name each target platform or outpost pool the org has registered. Omit a platform only for a lane that should inherit the default cloud environment.
2. **Fan out one verifier per platform.** In `cloud-native`, use direct `devin_session_create`. In `cloud-via-mcp`, create real cloud child sessions through the connected `devin-cloud` MCP server. Use the same prompt text, one platform per spec, completion notification where the lane supports it, and the exact ref or patch so every lane checks the same thing.
3. **Collect and compare.** Read each settled child's structured output or final message through the same lane that created it. In `cloud-native` that can be direct `devin_session_interact` `action="get"`; in `cloud-via-mcp` use the MCP session tools. A platform-specific failure is a finding on that platform, not a reason to rerun the fleet. A failure on every lane is a bug in the change.
4. **Iterate per platform.** Fix, then rerun only failed lanes. Cloud children can be resumed through the owning lane when their checkout state matters. Otherwise spawn fresh verifier sessions with the prior report and patch.
5. **Use durable orchestration for large fleets.** For five or more lanes, dependent stages, or resumable runs, use a dynamic workflow in `cloud-native` or cloud workflow orchestration through `cloud-via-mcp` when available. Local ad hoc loops are not crash-resumable fleet parity.

**Reply:** the lane, the matrix, each platform's verdict, any platform-specific findings, and what remains unverified.
