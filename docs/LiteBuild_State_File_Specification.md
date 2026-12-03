# LiteBuild State File Specification

## 1. Purpose 

**LiteBuild persists the identity of the fully expanded command last accepted for each workflow step.
The state file exists solely so a change in that command can trigger a rebuild.**

**LiteBuild determines file freshness exclusively from the filesystem:** a declared input is newer 
than an output only when the input's actual filesystem modification time is greater than the output's
actual filesystem modification time.

There are no other state-based rebuild conditions. In particular, state-file timestamps, input 
hashes, parameter hashes, output-path metadata, and the command template **must not** independently 
cause a rebuild.

This division is intentional:

- **State answers:** Has the actual generated command for this step changed?
- **Filesystem answers:** Is the actual output missing or older than any declared input?
- **Dependency graph answers:** Must the step run because a required upstream step will run?

A rebuild decision must be traceable to one of those three authorities or an explicit force-build
request.

## 2. State identity and naming

**A state record is keyed by workflow step name, not by output filename.** Each configuration/profile
combination has its own state file. A record therefore identifies `(canonical configuration path, profile, step name)`.

**Why step-keyed?** LiteBuild generates and schedules commands for named workflow steps. A step is 
the stable unit for comparing the current command with the previous command; its resolved output 
path may change as configuration changes. Output files instead serve as *filesystem artifacts* for existence and freshness tests.

**Why separate files per profile?** A step may expand into a different command under a different
profile. Its command identity must be compared against the previous command for that same profile, 
not against a different profile's command.

Continue the existing naming rule implemented by `get_state_file()`:

```text
<platformdirs LiteBuild user-state 
directory>/path_<10-char config-path SHA256>_<config-stem>_<profile-or-_default>.json
```

The canonical absolute configuration path is hashed to distinguish identically named 
configuration files in different directories. The human-readable stem and profile aid 
debugging. Filenames and state keys are independent of output mtimes.

**Scope boundary:** Duplicate output paths within one resolved workflow are rejected. 
Different profiles can intentionally reference the same physical output. This state 
format does not prove that a shared output was last produced by the current profile's 
command. Workflows sharing a physical output must ensure that the output is interchangeable 
across those profiles; otherwise they require separate output paths or an explicit 
ownership mechanism. This does not justify using stale state-file mtimes for freshness.

## 3. Why the expanded command is the rebuild identity

The **command template is not the executed operation**. Profile values, parameters, 
input/output paths, and substitutions can change the final command while leaving the 
template unchanged.

For example:

```text
Template:  gdal_translate {INPUTS} {OUTPUT} {PARAMETERS}
Command A: gdal_translate in.tif out.tif -outsize 1000 1000
Command B: gdal_translate in.tif out.tif -outsize 2000 2000
```

Hashing the template would incorrectly consider these the same operation. Instead:

1. Complete all command expansion and formatting using the normal `CommandGenerator` path.
2. Hash the **exact final command string passed to the executor**, using the existing 
SHA-256 hashing convention.
3. Compare only this command hash against the saved hash for that step.

**Consequence:** An unused parameter change, a rearrangement of configuration that yields 
the same executable string, or a template change that expands into the same command 
does **not** trigger a state-based rebuild. This is correct because the actual execution 
request has not changed.

**Dependency-declaration contract:** All inputs that affect the output must be declared, 
including configuration files read indirectly by a child program. A file not declared as 
an input cannot be freshness-checked reliably. This is a workflow configuration responsibility; 
it is not solved by independently invalidating builds from diagnostic hashes.

## 4. On-disk structure

The file is a JSON envelope with a top-level `version` and `steps` dictionary. Each entry is 
keyed by step name.

```json
{
  "version": 1,
  "steps": {
    "HazeLith": {
      "output": "cache/haze_lith.tif",
      "command_template": "gdal-helper haze {INPUTS} {OUTPUT} {PARAMETERS}",
      "expanded_command": "gdal-helper haze cache/world_eco_siliciclastic_sw.tif cache/haze_lith.tif",
      "command_hash": "<SHA-256 of expanded_command>",
      "input_hash": "<SHA-256 of resolved input-list>",
      "params_hash": "<SHA-256 of resolved parameters>"
    }
  }
}
```

| Field               | Why store it?                                                                                                                  | Can it trigger rebuilding?                        |
|---------------------|--------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------|
| `version`           | Reserved for future schema evolution. Initially `1`; stored but not used for version-based compatibility or rebuild decisions. | **No**                                            |
| `steps` / step name | Associate an operation with its named workflow step in the current config/profile state namespace.                             | Only to locate the command hash                   |
| `command_hash`      | Detect a change to the **fully expanded command**.                                                                             | **Yes — the only state field that can**           |
| `expanded_command`  | Allow inspection of the actual prior command without reconstructing older profile/config values.                               | No; hash is authoritative                         |
| `command_template`  | Explain the original command definition during diagnostics.                                                                    | No                                                |
| `input_hash`        | Diagnose changes to the resolved declared input list.                                                                          | No                                                |
| `params_hash`       | Diagnose changes to resolved parameters.                                                                                       | No                                                |
| `output`            | Show the resolved artifact path when inspecting state and logs.                                                                | No; output existence/freshness is checked on disk |

Do **not** store an output mtime, step completion timestamp, or a synthetic freshness timestamp. 
Re-reading the actual output's filesystem mtime is cheap, current, and authoritative; persisted 
timestamps become stale when another profile updates shared files.

## 5. Rebuild decision rules

For each step in the selected workflow, generate the current final command and resolve its 
declared inputs and output. A step is scheduled to run if **any** of the following applies:

1. **Explicit force request:** The caller requests a forced build.
2. **No state file:** This config/profile has never established a command baseline; schedule all 
selected steps.
3. **Missing output:** The resolved output file does not exist.
4. **Changed expanded command:** A valid current-format state record exists for the step and 
its `command_hash` differs from the hash of the current expanded command.
5. **Newer declared input:** At least one existing declared input has an actual filesystem mtime 
strictly greater than the actual output's filesystem mtime.
6. **Upstream rebuild:** A required upstream step is scheduled to run; dependent steps must also 
run, even when their current files look fresh before that execution.
7. **Missing step record in a current state file:** The step has no established command baseline; 
schedule that step to run.

Otherwise the step is **up to date**.

**Why propagate upstream rebuilds?** The downstream comparison happens during planning, before 
the upstream output has been regenerated. Its current timestamps cannot predict that future change.

**Why `>` rather than `>=` for mtimes?** Two files with equal timestamps do not establish that an 
input is newer; comparing strictly avoids unnecessary rebuilds on equal-resolution timestamps.

**Why rebuild if a current file lacks one step record?** Unlike a known obsolete file, there is
no accepted prior command identity for that step, so the planner cannot guarantee the current 
expanded command is unchanged.

If a declared input is missing and is **not** produced by a step in the selected workflow, report 
a clear error. For an input that a selected upstream step will produce, preserve normal DAG 
scheduling rather than treating its pre-build absence as a missing external input.

**Explicit non-triggers:** `input_hash` changed; `params_hash` changed; template changed but 
expanded command did not; stored `output` changed; state-file mtime changed. Those facts can 
appear in diagnostics but may never be promoted to independent rebuild reasons.

**Post-Execution validation**
After a command completes with exit code 0:
1. Verify the expected output exists.
2. Read the actual filesystem modification time of the output.
3. Compare it against the actual modification time of every declared input.
4. Fail the step if any input is newer than the output.
5. Do not update the step's state record.
6. Stop scheduling dependent steps, using LiteBuild's existing failure handling.

## 6. Missing, obsolete, and current state files

The engine/state manager must classify the physical state file **before** planning. These cases 
are not interchangeable:

| Classification | Meaning | Rebuild behavior | Resulting state |
|---|---|---|---|
| **MISSING** | No state file exists | Force all selected steps: there is no recorded command baseline | Write new-format records after successful execution |
| **OBSOLETE** | Existing file matches the old structure, whose command hash represents the template | **Assume command unchanged**; decide using output existence, actual file mtimes, DAG propagation, and explicit force | Adopt skipped, filesystem-current outputs into new-format records; write executed steps after success; replace old-format file atomically |
| **CURRENT** | Valid new-format JSON envelope and records | Compare expanded-command hash and filesystem freshness; missing individual record forces that step | Update records for successful runs; retain appropriate unchanged records |
| **MALFORMED** | Unreadable/invalid JSON or structurally invalid current-format file | Fail with an actionable error; do not silently claim commands are unchanged | Do not overwrite as a recovery shortcut |

**Why is obsolete different from missing?** The obsolete file demonstrates that a prior 
LiteBuild build context existed, but its *template-based* command hashes cannot be compared 
with expanded-command hashes. Assuming commands unchanged for this one-time transition permits 
filesystem-current, expensive outputs to be adopted without gratuitous regeneration. A wholly 
absent file has no such recorded baseline and requires a full initial build.

**Why no migration?** Old records lack the expanded command, so no trustworthy expanded-command 
identity can be recovered. Ignore their command hashes and timestamps, and write a fresh state 
file. Do not convert old template hashes into the new command-hash field.

**Version policy:** Always write `"version": 1`. Require an integer version field when validating 
the new structural envelope, but **do not use its numeric value** to decide compatibility or 
to schedule builds. Detect the known obsolete format structurally. Version handling beyond 
this is deferred.

## 7. Diagnostic logging

All planning diagnostics use single-line, searchable `BUILD_PLAN` messages compatible with the 
existing GeoFramework Console and plain-text export.

**Change-only hash diagnostics** — when a valid previous record exists, compare each diagnostic 
field and log only differences, using exactly this format:

```text
BUILD_PLAN HASH step=HazeLith command changed
BUILD_PLAN HASH step=HazeLith template changed
BUILD_PLAN HASH step=HazeLith inputs changed
BUILD_PLAN HASH step=HazeLith params changed
```

If only command and params differ, only those two lines appear. If nothing differs, emit 
no `BUILD_PLAN HASH` messages. Do not log these as changes when no comparable prior record 
exists. The template comparison may be made through a derived template hash; the template hash
need not be stored independently because the prior template string is stored.

**Crucial distinction:** Only `command changed` can cause a state-based rebuild; the other 
messages are explanatory. Changed input-file contents/timestamps are handled separately by 
filesystem checks, not by `input_hash`.

Continue logging `BUILD_PLAN START`, `STATE_FILE` / `STATE_STATUS`, `FILE`, `STEP`, and 
`END` to expose actual decisions. `BUILD_PLAN FILE` must show **real filesystem timestamps**; 
it must not present a persisted timestamp as the freshness reference. For completed executions,
record each output's resulting actual filesystem mtime through the executor's completion 
logging, not in the state file.

## 8. Writing state safely

- **Successful execution:** Save the new record containing the command identity and diagnostic 
fields for that step.
- **Adoption of obsolete state:** When a step is skipped because the existing output is 
filesystem-current, save its current expanded-command identity without executing it. This 
establishes a valid baseline in the replacement file.
- **Current state, unchanged step:** Preserve its accepted record; do not regenerate files or 
introduce a freshness timestamp.
- **Failure:** Never record a failed step's attempted command as successfully accepted. Previously
successful records may remain.
- **Atomicity:** Write a complete temporary JSON file in the destination directory, flush/sync 
it, and atomically replace the target. This prevents partially written state files if execution is
interrupted.

**Why write after success?** Recording a new command before the output exists could make a later 
run incorrectly believe that command had already produced the artifact.

## 9. Ownership by module

| Module | Responsibility |
|---|---|
| `CommandGenerator` | Produce the exact expanded command and its SHA-256 hash; also expose the original template, resolved input list, and diagnostic hashes |
| `BuildPlanner` | Decide rebuilds using the contract in §5; compare actual filesystem mtimes; propagate DAG rebuilds; emit change-only `BUILD_PLAN HASH` messages |
| `BuildStateManager` (in `build_engine.py`) | Classify MISSING/OBSOLETE/CURRENT, validate the new envelope, load step records, and atomically save the new versioned format |
| `BuildEngine` | Resolve the per-config/profile state-file path, pass state status into planning policy, and coordinate plan/executor |
| `BuildExecutor` | Save records for successful execution and explicitly adopted outputs; do not persist timestamps or save failed command identities |

## 10. Required tests and acceptance criteria

1. **Stable second run:** Identical expanded commands and filesystem-current outputs -> zero steps scheduled.
2. **Command change:** Same template, changed substituted parameter produces a changed final command -> rebuild.
3. **No command change:** Unused parameter changes but the final command is identical -> no state-driven rebuild; diagnostic `params changed` only.
4. **Diagnostic-only input list:** A change in declared input names that does not affect the final command -> `inputs changed` may be logged, but does not itself trigger rebuild; normal filesystem tests still apply.
5. **Filesystem freshness:** An input newer than its output -> rebuild, irrespective of what state-file timestamps used to say.
6. **Missing output:** Missing output -> rebuild even when command hash matches.
7. **Upstream effect:** Rebuilding a producer schedules its DAG dependents.
8. **Missing state file:** Force a first full build even if old outputs happen to exist.
9. **Obsolete state file:** Do not compare template hashes; adopt filesystem-current steps and rebuild only files made stale by other rules.
10. **Current file with missing step key:** Rebuild that step, rather than silently adopting it.
11. **State integrity:** A failed step does not write its new command identity; saved state has `version: 1`, `steps`, and no timestamps.
12. **Cross-profile regression:** A -> B -> A does not spuriously rebuild merely because B refreshed shared output files and A's old state metadata refers to an earlier run.

### Implementation conformance note (as of the four uploaded revisions)

The revised `BuildPlanner` still adopts an output when the step key is missing, regardless of whether the state file is obsolete or current. **That does not meet rule 7 / test 10.** The integration must pass the state-file classification to planning so only the obsolete-file path permits adoption of absent records. Do not treat this implementation behavior as the intended specification.

---

**Invariant:** *The saved expanded-command hash is LiteBuild's sole state-based invalidation signal. Actual filesystem timestamps are its sole file-freshness signal. The workflow DAG propagates rebuild requirements.*
