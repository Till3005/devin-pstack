---
name: principle-encode-lessons-in-structure
description: "Apply when you catch yourself writing the same instruction a second time, or notice a recurring correction. Encode the rule as a lint, metadata flag, runtime check, or script instead of more text."
---

# Encode Lessons in Structure

When you catch yourself writing the same instruction a second time, stop writing it. Encode the rule where it cannot be ignored: a lint whose error names the fix, a type that makes the wrong state unrepresentable, a metadata flag, a runtime check, or a script that enforces the shape.

Text is the weakest enforcement. Instructions get skimmed, forgotten, and outdated; structure runs every time. Choose the strongest level that works: architecture first, then types, then a lint or test, and prose last.

If the lesson needs judgment and cannot be encoded, make the instruction more prominent and add an example of the failure mode.

**Corollary:** If the fix is structural, only use the structural fix. The instruction is the symptom.
