# Optimize CI

Run a checkpointed `ce-optimize` pass on continuous integration through its Phase 1 baseline and approval gate, then resume experiments when you reply in the run's chat.

- **Cadence:** Saturday at 09:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** The Compound Engineering `ce-optimize` skill and access to the target repository's CI configuration. Each run also needs a clone of your private automation-state repository; see [Shared run state](README.md#shared-run-state). The prompt expects a measurement harness in that repository's `optimize-ci/harness/` folder, with a README naming its commands.

## Setup

Use a repository-specific slug in the prompt (`optimize-ci-<repository name>`) and replace `<repository name>` and `<your private automation-state repository>` before pasting it into Orca (leave `<state-root>` as written; `ce-optimize` fills in each run's dated path). Keep the automation paused while validating its first manual run.

The prompt supplies the goal, prior decisions, measurement harness, and durable state root; `ce-optimize` owns Phase 0 through Phase 4 natively. Each scheduled run executes Phase 0 (`spec.yaml`, CP-0) and Phase 1 (measured baseline in `experiment-log.yaml`, CP-1), then stops at `ce-optimize`'s Phase 1 user approval gate. When you reply in the run's Orca chat to proceed, `ce-optimize` resumes Phase 2 through Phase 4 from the saved ledger.

In this prompt, **Verify** means the repository's local full verification command (for example, the pre-push or task-runner check that runs lint, typecheck, build, and test suites before pushing). Replace "Verify" with your project's command name if it uses another label, or drop local Verify from the goal if your project does not record local verification timings.

Orca starts each run in a fresh worktree, so `ce-optimize`'s default `.context/` directory would vanish between runs. Naming `$HOME/.local/state/ci-optimize/<repository name>/` as the durable per-host state root keeps `spec.yaml`, `experiment-log.yaml`, and downloaded harness cache outside any checkout on that host. Put the shared measurement scripts in the `optimize-ci/harness/` folder of your private automation-state repository (`~/.local/state/automation-runs`), with a `README.md` naming two commands:

- **Pull-request minutes command:** computes hosted pull-request runner minutes per merged pull request for a reviewed week by one fixed method, caching downloaded GitHub API responses under `$HOME/.local/state/ci-optimize/<repository name>/`.
- **Local command:** reads this host's local Verify history (suite duration, reuse of saved results, and failed attempts) and documents the baseline window to compare against.

## Prompt

```text
Before starting, confirm the `ce-optimize` skill is available to the selected agent. If it is missing or cannot load, report it and stop. Do not install or update skills or plugins.

History: clone or update <your private automation-state repository> at `~/.local/state/automation-runs`. Read `optimize-ci-<repository name>` runs and owner decisions before starting. Follow that history repository's README for storage instructions, using its helper when available or its documented Git steps otherwise. Revisit declined items only with new evidence.

Run `ce-optimize` natively to reduce hosted CI runner minutes per merged pull request and local Verify duration (the repository's local full verification command):

- Measurement harness: use the scripts in the history clone's `optimize-ci/harness/` (its README names the commands). If this run fixes a harness file, commit and push that change before saving the run summary.
- Durable state root: use `$HOME/.local/state/ci-optimize/<repository name>/` as the per-host durable state root so `spec.yaml`, `experiment-log.yaml`, and downloaded harness cache survive Orca's per-run worktrees instead of landing in `.context/`. Use a dated spec name so each scheduled run gets its own `<state-root>` directory under that root.

Execute `ce-optimize` through Phase 0 (`spec.yaml`, CP-0) and Phase 1 (harness baseline recorded in `experiment-log.yaml`, CP-1), then stop at `ce-optimize`'s Phase 1 user approval gate. Do not enter Phase 2, spend unapproved budget, edit repository code, create issues, or open pull requests before approval.

A report-only pass without verified `spec.yaml` and `experiment-log.yaml` files on disk is not a completed optimization. If Phase 0 or Phase 1 fails or cannot verify both files, report the blocker and stop.

Once CP-1 is verified on disk, save a short run summary to `optimize-ci-<repository name>` in `~/.local/state/automation-runs` naming the actual dated `<state-root>`, the verified checkpoint (`CP-1`), the measured baseline (naming the host for local Verify), and the exact `/ce-optimize <state-root>/spec.yaml` resume command. Present the Phase 1 approval gate and stop.

When I reply in this chat to proceed, resume `ce-optimize` natively from that ledger through Phase 2–4 and record my decisions in `optimize-ci-<repository name>` history.
```

## Measurement notes

The harness measures two workloads:

- **Hosted:** pull-request runner minutes per merged pull request, by one fixed
  method, so weeks can be compared.
- **Local:** Verify duration per suite, reuse of saved results, and failed
  attempts, read from the task runner's history on the host that ran the
  verifies. The harness this was written for reads Nx's task history, which
  records no run id, so it groups tasks into runs by time gaps. Another host
  has its own history, so its numbers are reported with the host name and are
  not compared across hosts; local timings also vary with machine load and
  overlapping verifies.

## Verify setup

Before enabling the schedule, run the job once manually and check that:

1. `ce-optimize` loads without installing or updating any skill or plugin, and the run reads prior `optimize-ci-<repository name>` runs and decisions from `~/.local/state/automation-runs`.
2. Both `spec.yaml` (CP-0) and `experiment-log.yaml` (CP-1, with the measured baseline) exist on disk inside the dated `<state-root>` under `$HOME/.local/state/ci-optimize/<repository name>/` — not inside the run worktree's `.context/` directory. **Fail this check if the run produces only a prose report without verified `spec.yaml` and `experiment-log.yaml` files on disk.**
3. The run stops at `ce-optimize`'s Phase 1 user approval gate without running Phase 2 experiments, editing repository code, creating issues, or opening pull requests.
4. The saved summary under `optimize-ci-<repository name>` in `~/.local/state/automation-runs` names the actual dated `<state-root>`, confirms `CP-1` is verified, and includes the exact `/ce-optimize <state-root>/spec.yaml` resume command.
5. Replying in the run's chat to proceed resumes `ce-optimize` natively into Phase 2–4 from the saved ledger and records your decisions in `optimize-ci-<repository name>` history.
