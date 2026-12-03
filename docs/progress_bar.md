# LiteBuild —  Progress Estimation

## Overview

LiteBuild will use a time-based progress indicator when historical execution 
times are available. If historical timing is not available the progress bar will
be number of steps completed vs total.

LiteBuild tracks individual steps _by profile_ in its persistent build state. This state will also 
record the actual execution duration of each successfully completed step. Note that all steps will likely
have different duration and the same step will be different for a different profile.

On subsequent builds, use those durations to estimate total execution time and display elapsed and remaining time.

The goal is a simple, useful progress estimate without introducing complex scheduling predictions or changing 
incremental build behavior.

## 1. Historical Execution Times

Extend each step's existing state record with an optional field:

```json
{
  "steps": {
    "BroadHillshade": {
      "output": "build/Sandia/Sandia_hillshade_broad.tif",
      "command_hash": "...",
      "input_hash": "...",
      "params_hash": "...",
      "elapsed_s": 260.44
    }
  }
}
```

### Rules

- Record the actual wall-clock execution duration of each successfully completed step.
- Maintain separate histories for each profile using the existing profile-specific state files.
- Store the most recent successful duration, not an average.
- Do not update durations for skipped, cached, failed, stopped, or interrupted steps.
- Preserve existing durations when state records are refreshed without executing their commands.
- `elapsed_s` must be a finite, positive number to qualify for estimation.

Historical timing is informational metadata. It must never affect rebuild decisions, command hashes, dependency 
analysis, or filesystem freshness checks.

The field is optional and does not require a state-file version migration.

## 2. Progress Mode Selection

At planning time, after LiteBuild has identified all steps scheduled for execution, choose one of two progress modes.

**Time-based mode**

Use time-based progress only when every scheduled step has a valid historical duration.

**Step-count mode**

If any scheduled step lacks a valid duration, use the existing step-count progress indicator for the entire build.

The selected mode is fixed for that build. It must not change during execution, even as successful steps acquire timing history.

Skipped steps do not require timing data.

If no steps need execution, preserve the existing up-to-date behavior.

## 3. Estimated Total Duration

In time-based mode, sum the historical durations of all scheduled steps:

\[
T_{\text{estimated}}=\sum_{s \in \text{scheduled steps}}T_s
\]

Do not include skipped or cached steps.

### Parallel Execution

Assume zero parallel speedup.

Although LiteBuild may execute multiple steps concurrently, simply sum their historical durations.

Do not attempt to predict worker scheduling, DAG critical paths, or parallel efficiency.

This deliberately favors a conservative, straightforward estimate.

Freeze the estimated total at build start. Do not recalculate it as individual steps complete.

## 4. Progress Calculation

Measure actual wall-clock elapsed time from the start of step execution using a monotonic clock.

\[
T_{\text{elapsed}}=\text{now}-\text{execution start}
\]

While the build is running:

\[
\text{Progress}=\min\left(99,\ 100\frac{T_{\text{elapsed}}}{T_{\text{estimated}}}\right)
\]

\[
T_{\text{remaining}}=\max\left(0.01T_{\text{estimated}},\ T_{\text{estimated}}-T_{\text{elapsed}}\right)
\]

This ensures:

- Progress cannot reach 100% before successful completion.
- Remaining time cannot reach zero while execution is underway.
- The minimum remaining estimate is 1% of the original estimated total.
- A build that exceeds its estimate remains at a maximum of 99% progress until completion.

Round displayed remaining seconds upward so that the UI does not show `0:00 remaining` during execution.

On successful completion, set progress to 100% and remaining time to zero.

On failure, stop, or interruption, freeze the progress display at its current value without marking it complete.

## 5. User Interface

Use the existing `BuildProfilePanel` progress bar and timing display.

### Time-based mode

Replace the step-count text with:

```text
4:21 elapsed. 1:12 remaining
```

The progress bar reflects actual elapsed wall-clock time relative to the frozen estimated total.

### Step-count mode

Retain the existing display:

```text
4/5 steps complete
```

Continue showing elapsed time as currently implemented.

### Formatting

- Use `M:SS` for durations below one hour.
- Use `H:MM:SS` for longer durations.
- Use tabular numerals and fixed-width timing fields so changing numbers do not cause the display to jump.
- Refresh time-based progress regularly, approximately every 500 ms.
- Do not add individual duration estimates to step labels.
- Preserve the existing step-status grid, status colors, and running-step animation.

The interface should remain visually simple, with one progress bar and one timing summary.

## 6. State and Status Integration

The implementation should use the existing LiteBuild components rather than introduce a separate timing database.

| Component | Responsibility |
|---|---|
| `BuildExecutor` | Measure successful step execution time and persist `elapsed_s` |
| `BuildStateManager` | Load, validate, and preserve optional timing metadata |
| `BuildPlanner` | Obtain historical durations for scheduled steps and determine whether complete timing history exists |
| Build status protocol | Communicate progress mode and estimated total duration to the client |
| `BuildStatusModel` | Track execution start, elapsed time, progress mode, estimated total, and terminal state |
| `BuildProfilePanel` | Display time-based or step-count progress |

The UI should not directly read or interpret LiteBuild state files. Timing information should flow through the existing build status protocol.

The status model should own progress calculation; the panel should own formatting and presentation.

## 7. Compatibility and Failure Handling

The enhancement must preserve all existing build behavior.

In particular:

- Old state files without `elapsed_s` remain valid.
- Missing timing information triggers step-count mode, not a rebuild.
- Updating timing metadata does not change command identity.
- Successful timing metadata survives up-to-date and adopted-state updates.
- Unsuccessful executions do not overwrite valid historical durations.
- A terminated process must not leave the progress indicator running indefinitely.
- Existing STOPPED, FAILED, and INTERRUPTED status reconciliation remains authoritative.

Timing metadata should be written as part of the existing atomic state-file update mechanism.

## 8. Acceptance Tests

1. **Existing state without timing:** A build uses step-count progress and records execution durations as steps succeed.
2. **Complete timing history:** A subsequent build of those steps uses time-based progress.
3. **Partial timing history:** One missing duration causes the entire build to use step-count mode.
4. **Cached steps:** Cached steps do not contribute to the estimated total and do not lose previously stored timing.
5. **Parallel execution:** Estimated total equals the sum of scheduled-step durations without a parallelism adjustment.
6. **Overrunning estimate:** Progress stops at 99%; remaining time never drops below 1% of the initial total while running.
7. **Successful completion:** Progress becomes 100%, remaining time becomes `0:00`.
8. **Failure or interruption:** Progress freezes; previously recorded successful durations are preserved.
9. **Profile independence:** Sandia and USWest retain separate historical durations for identically named steps.
10. **Incremental build regression:** The addition of timing metadata does not change rebuild decisions, including consecutive runs and cross-profile builds.

## 9. Non-Goals

This initial enhancement does not include:

- Moving averages or multiple historical samples.
- Per-step timing estimates displayed in the UI.
- Parallel execution speedup prediction.
- Critical-path analysis.
- Dynamic recalibration of total estimated duration.
- Estimating unknown step durations.
- Changes to LiteBuild's rebuild logic or dependency graph.

## Summary

Historical timing provides a practical improvement over counting completed steps while keeping LiteBuild's architecture straightforward.

The central design principle is:

**When complete historical timing exists, display actual elapsed time against the sum of expected step durations. Otherwise, retain the existing step-count progress indicator.**

Timing is learned automatically through normal builds and stored alongside existing step state, without affecting incremental build correctness.
