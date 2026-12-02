import assert from "node:assert/strict";

// Minimal bun:test `expect` surface for node:test. Keep this in sync with the
// matchers the suite actually uses; add one only when a test needs it.

type ErrorClass = abstract new (...args: never[]) => Error;
type ThrowExpectation = string | ErrorClass | RegExp | undefined;

function matchObject(actual: unknown, expected: unknown, path: string): void {
  if (Array.isArray(expected)) {
    assert.ok(Array.isArray(actual), `${path}: expected an array`);
    assert.strictEqual(
      actual.length,
      expected.length,
      `${path}: array length`
    );
    expected.forEach((item, index) =>
      matchObject(actual[index], item, `${path}[${index}]`)
    );
    return;
  }
  if (typeof expected === "object" && expected !== null) {
    assert.ok(
      typeof actual === "object" && actual !== null,
      `${path}: expected an object`
    );
    for (const [key, value] of Object.entries(expected))
      matchObject(
        (actual as Record<string, unknown>)[key],
        value,
        `${path}.${key}`
      );
    return;
  }
  assert.deepStrictEqual(actual, expected, path);
}

function thrownMatches(error: unknown, expected: ThrowExpectation): boolean {
  if (expected === undefined) return true;
  if (typeof expected === "string")
    return error instanceof Error && error.message.includes(expected);
  if (expected instanceof RegExp)
    return error instanceof Error && expected.test(error.message);
  return error instanceof expected;
}

interface Matchers {
  readonly not: Matchers;
  readonly rejects: {
    toBeInstanceOf(expected: ErrorClass): Promise<void>;
    toThrow(expected?: ThrowExpectation): Promise<void>;
  };
  toBe(expected: unknown): void;
  toEqual(expected: unknown): void;
  toMatchObject(expected: unknown): void;
  toContain(expected: unknown): void;
  toHaveLength(length: number): void;
  toBeNull(): void;
  toBeUndefined(): void;
  toBeInstanceOf(expected: new (...args: never[]) => unknown): void;
  toThrow(expected?: ThrowExpectation): void;
}

function build(actual: unknown, negated: boolean): Matchers {
  const run = (check: () => void): void => {
    if (!negated) return check();
    try {
      check();
    } catch {
      return;
    }
    assert.fail("expected the assertion to fail");
  };
  return {
    get not() {
      return build(actual, true);
    },
    get rejects() {
      const promise = actual as Promise<unknown>;
      return {
        async toBeInstanceOf(expected: ErrorClass) {
          await assert.rejects(promise, (error) => error instanceof expected);
        },
        async toThrow(expected?: ThrowExpectation) {
          await assert.rejects(promise, (error) =>
            thrownMatches(error, expected)
          );
        },
      };
    },
    toBe(expected) {
      run(() => assert.strictEqual(actual, expected));
    },
    toEqual(expected) {
      run(() => assert.deepStrictEqual(actual, expected));
    },
    toMatchObject(expected) {
      run(() => matchObject(actual, expected, "value"));
    },
    toContain(expected) {
      run(() => {
        if (typeof actual === "string" && typeof expected === "string") {
          assert.ok(
            actual.includes(expected),
            `expected ${JSON.stringify(actual)} to contain ${JSON.stringify(expected)}`
          );
          return;
        }
        if (Array.isArray(actual)) {
          assert.ok(
            actual.includes(expected),
            `expected the array to contain ${JSON.stringify(expected)}`
          );
          return;
        }
        assert.fail("toContain needs a string or an array");
      });
    },
    toHaveLength(length) {
      run(() =>
        assert.strictEqual(
          (actual as { readonly length: number }).length,
          length
        )
      );
    },
    toBeNull() {
      run(() => assert.strictEqual(actual, null));
    },
    toBeUndefined() {
      run(() => assert.strictEqual(actual, undefined));
    },
    toBeInstanceOf(expected) {
      run(() =>
        assert.ok(
          actual instanceof expected,
          `expected an instance of ${expected.name}`
        )
      );
    },
    toThrow(expected) {
      run(() => {
        assert.strictEqual(
          typeof actual,
          "function",
          "toThrow needs a function"
        );
        assert.throws(actual as () => void, (error) =>
          thrownMatches(error, expected)
        );
      });
    },
  };
}

export function expect(actual: unknown): Matchers {
  return build(actual, false);
}
