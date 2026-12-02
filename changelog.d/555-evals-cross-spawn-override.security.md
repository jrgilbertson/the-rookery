- The eval harness's `evals/package.json` overrides `cross-spawn` to `^7.1.0`,
  so `evals/package-lock.json` resolves it to 7.1.2 instead of the 7.0.6 that
  `@opencode-ai/sdk` pins, clearing the critical Windows command-injection
  advisory GHSA-ghv9-86vm-4v8m.
