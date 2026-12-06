## `LiteBuild`

**Modules:**

- [**build_engine**](#LiteBuild.build_engine) – 
- [**build_executor**](#LiteBuild.build_executor) – 
- [**build_logger**](#LiteBuild.build_logger) – 
- [**build_manifest**](#LiteBuild.build_manifest) – Serialize LiteBuild's resolved workflow as a stable, profile-scoped YAML build manifest.
- [**build_planner**](#LiteBuild.build_planner) – 
- [**build_reporter**](#LiteBuild.build_reporter) – 
- [**build_util**](#LiteBuild.build_util) – 
- [**build_workers**](#LiteBuild.build_workers) – 
- [**command_generator**](#LiteBuild.command_generator) – 
- [**common**](#LiteBuild.common) – 
- [**config_loader**](#LiteBuild.config_loader) – 
- [**dependency_graph**](#LiteBuild.dependency_graph) – 
- [**html_writer**](#LiteBuild.html_writer) – 
- [**lite_build_controller**](#LiteBuild.lite_build_controller) – 
- [**lite_build_runner**](#LiteBuild.lite_build_runner) – 
- [**litebuild**](#LiteBuild.litebuild) – 
- [**markdown_writer**](#LiteBuild.markdown_writer) – 
- [**namespace_resolver**](#LiteBuild.namespace_resolver) – Resolve explicitly owned LiteBuild configuration references.
- [**provenance**](#LiteBuild.provenance) – Shared provenance analysis for LiteBuild.
- [**schema**](#LiteBuild.schema) – 
- [**severity_formatter**](#LiteBuild.severity_formatter) – Shared line-oriented severity formatting for CLI tools and LiteBuild.
- [**sleep_inhibitor**](#LiteBuild.sleep_inhibitor) – 
- [**status_emitter**](#LiteBuild.status_emitter) – 
- [**status_message**](#LiteBuild.status_message) – 
- [**tools**](#LiteBuild.tools) – 
- [**validate_environment**](#LiteBuild.validate_environment) – Validate project command-line tool.

### `LiteBuild.build_engine`

**Classes:**

- [**BuildEngine**](#LiteBuild.build_engine.BuildEngine) – High-level facade for planning and executing LiteBuild workflows.
- [**BuildResult**](#LiteBuild.build_engine.BuildResult) – Outcome of one LiteBuild profile build.
- [**BuildStateManager**](#LiteBuild.build_engine.BuildStateManager) – Manage profile-scoped command identity, with atomic state-file writes.
- [**StateFileStatus**](#LiteBuild.build_engine.StateFileStatus) – How the state file was found; independent of its optional version field.
- [**StopTokenProtocol**](#LiteBuild.build_engine.StopTokenProtocol) – Minimal cooperative-stop contract consumed by the build engine.

**Functions:**

- [**get_state_file**](#LiteBuild.build_engine.get_state_file) – Return the canonical state-file path for one config/profile context.
- [**setup_worker_logger**](#LiteBuild.build_engine.setup_worker_logger) – Set the process-local logger for a worker process.

**Attributes:**

- [**STATE_DIRECTORY**](#LiteBuild.build_engine.STATE_DIRECTORY) – 
- [**STATE_FILE_VERSION**](#LiteBuild.build_engine.STATE_FILE_VERSION) – 

#### `LiteBuild.build_engine.BuildEngine`

```python
BuildEngine(config_data, config_filepath=None, max_workers=4, cli_vars=None)
```

High-level facade for planning and executing LiteBuild workflows.

**Functions:**

- [**describe**](#LiteBuild.build_engine.BuildEngine.describe) – Generate workflow documentation using the selected writer.
- [**execute**](#LiteBuild.build_engine.BuildEngine.execute) – Plan and execute one LiteBuild build.
- [**from_file**](#LiteBuild.build_engine.BuildEngine.from_file) – Create a BuildEngine from a validated LiteBuild configuration file.
- [**get_group_list**](#LiteBuild.build_engine.BuildEngine.get_group_list) – Return configured profile groups.
- [**get_profile_list**](#LiteBuild.build_engine.BuildEngine.get_profile_list) – Return configured profiles.
- [**has_profile**](#LiteBuild.build_engine.BuildEngine.has_profile) – Return whether a profile exists.
- [**refresh_manifest**](#LiteBuild.build_engine.BuildEngine.refresh_manifest) – Regenerate one profile manifest without planning or executing steps.
- [**resolve_profile_group**](#LiteBuild.build_engine.BuildEngine.resolve_profile_group) – Resolve a profile group to its ordered profile names.

**Attributes:**

- [**config**](#LiteBuild.build_engine.BuildEngine.config) – 
- [**config_filepath**](#LiteBuild.build_engine.BuildEngine.config_filepath) – 
- [**max_workers**](#LiteBuild.build_engine.BuildEngine.max_workers) – 

##### `LiteBuild.build_engine.BuildEngine.config`

```python
config = config_data
```

##### `LiteBuild.build_engine.BuildEngine.config_filepath`

```python
config_filepath = Path(config_filepath).expanduser().resolve() if config_filepath is not None else None
```

##### `LiteBuild.build_engine.BuildEngine.describe`

```python
describe(profile_name, output_format='md')
```

Generate workflow documentation using the selected writer.

**Parameters:**

- **profile_name** (<code>[str](#str)</code>) – Profile whose resolved workflow is documented.
- **output_format** (<code>[str](#str)</code>) – Document format, ``md`` or ``html``. Defaults to Markdown.

**Returns:**

- <code>[str](#str)</code> – Generated documentation in the requested format.

##### `LiteBuild.build_engine.BuildEngine.execute`

```python
execute(final_step_name, profile_name='', logger=None, status_emitter=None, force_rebuild=False, profile_index=1, profile_total=1, stop_token=None)
```

Plan and execute one LiteBuild build.

Human-readable diagnostic output is written through ``BuildLogger``.
Structured build state is emitted independently through ``StatusEmitter``.

Profile/group lifecycle messages are owned by the higher-level
orchestration layer. This method owns the build envelope and delegates
step-level status to ``BuildExecutor``.

A cooperative stop request prevents the executor from dispatching new
steps while allowing already-running steps to finish. The returned
``BuildResult`` distinguishes that condition from build failure.

**Parameters:**

- **stop_token** (<code>[StopTokenProtocol](#LiteBuild.build_engine.StopTokenProtocol) | None</code>) – Optional cooperative-stop state shared with the caller
and ``BuildExecutor``.

**Raises:**

- <code>[RuntimeError](#RuntimeError)</code> – If execution is requested without ``max_workers``.

##### `LiteBuild.build_engine.BuildEngine.from_file`

```python
from_file(config_filepath, max_workers=None, cli_vars=None)
```

Create a BuildEngine from a validated LiteBuild configuration file.

``max_workers`` is optional for read-only operations such as profile
discovery and workflow description. Build execution requires it.

##### `LiteBuild.build_engine.BuildEngine.get_group_list`

```python
get_group_list()
```

Return configured profile groups.

##### `LiteBuild.build_engine.BuildEngine.get_profile_list`

```python
get_profile_list()
```

Return configured profiles.

##### `LiteBuild.build_engine.BuildEngine.has_profile`

```python
has_profile(profile_name)
```

Return whether a profile exists.

##### `LiteBuild.build_engine.BuildEngine.max_workers`

```python
max_workers = max_workers
```

##### `LiteBuild.build_engine.BuildEngine.refresh_manifest`

```python
refresh_manifest(*, profile_name, final_step_name, project_root)
```

Regenerate one profile manifest without planning or executing steps.

**Parameters:**

- **profile_name** (<code>[str](#str)</code>) – LiteBuild profile to resolve.
- **final_step_name** (<code>[str](#str)</code>) – Workflow consumer whose dependencies must be included.
- **project_root** (<code>[Path](#pathlib.Path)</code>) – Root directory used to resolve workflow file paths.

**Returns:**

- <code>[Path](#pathlib.Path)</code> – Path to the generated manifest.

**Raises:**

- <code>[ValueError](#ValueError)</code> – If manifest output is not configured.

##### `LiteBuild.build_engine.BuildEngine.resolve_profile_group`

```python
resolve_profile_group(group_name)
```

Resolve a profile group to its ordered profile names.

PROFILE_GROUPS maps group names to nonempty ordered lists of exact
PROFILES names, allowing multiple build contexts to be selected together.

**Raises:**

- <code>[ValueError](#ValueError)</code> – If the group is missing, empty, or references an
undefined profile.

#### `LiteBuild.build_engine.BuildResult`

Bases: <code>[Enum](#enum.Enum)</code>

Outcome of one LiteBuild profile build.

**Attributes:**

- [**COMPLETED**](#LiteBuild.build_engine.BuildResult.COMPLETED) – 
- [**FAILED**](#LiteBuild.build_engine.BuildResult.FAILED) – 
- [**STOPPED**](#LiteBuild.build_engine.BuildResult.STOPPED) – 

##### `LiteBuild.build_engine.BuildResult.COMPLETED`

```python
COMPLETED = auto()
```

##### `LiteBuild.build_engine.BuildResult.FAILED`

```python
FAILED = auto()
```

##### `LiteBuild.build_engine.BuildResult.STOPPED`

```python
STOPPED = auto()
```

#### `LiteBuild.build_engine.BuildStateManager`

```python
BuildStateManager(state_file_path)
```

Manage profile-scoped command identity, with atomic state-file writes.

load_state() returns a mutable *step map*, not the on-disk envelope, so the
planner and executor continue to address records by workflow step name.
The file format is {"version": 1, "steps": {step_name: record, ...}}.
File timestamps are never part of this state schema. An optional ``elapsed_s``
stores the last successful execution duration for progress estimation only.

**Functions:**

- [**load_state**](#LiteBuild.build_engine.BuildStateManager.load_state) – Load current state, or return an empty step map for missing/old state.
- [**save_state**](#LiteBuild.build_engine.BuildStateManager.save_state) – Atomically save the step map in the new versioned state envelope.

**Attributes:**

- [**state_file_path**](#LiteBuild.build_engine.BuildStateManager.state_file_path) – 
- [**status**](#LiteBuild.build_engine.BuildStateManager.status) – 

##### `LiteBuild.build_engine.BuildStateManager.load_state`

```python
load_state()
```

Load current state, or return an empty step map for missing/old state.

Obsolete state is deliberately not migrated: legacy command hashes were
calculated from templates and cannot be compared with expanded-command
hashes. Malformed current-schema files are rejected rather than reset.

##### `LiteBuild.build_engine.BuildStateManager.save_state`

```python
save_state(state)
```

Atomically save the step map in the new versioned state envelope.

##### `LiteBuild.build_engine.BuildStateManager.state_file_path`

```python
state_file_path = Path(state_file_path)
```

##### `LiteBuild.build_engine.BuildStateManager.status`

```python
status = StateFileStatus.MISSING
```

#### `LiteBuild.build_engine.STATE_DIRECTORY`

```python
STATE_DIRECTORY = PlatformDirs('LiteBuild', appauthor=False).user_state_path
```

#### `LiteBuild.build_engine.STATE_FILE_VERSION`

```python
STATE_FILE_VERSION = 1
```

#### `LiteBuild.build_engine.StateFileStatus`

Bases: <code>[Enum](#enum.Enum)</code>

How the state file was found; independent of its optional version field.

**Attributes:**

- [**CURRENT**](#LiteBuild.build_engine.StateFileStatus.CURRENT) – 
- [**MISSING**](#LiteBuild.build_engine.StateFileStatus.MISSING) – 
- [**OBSOLETE**](#LiteBuild.build_engine.StateFileStatus.OBSOLETE) – 

##### `LiteBuild.build_engine.StateFileStatus.CURRENT`

```python
CURRENT = auto()
```

##### `LiteBuild.build_engine.StateFileStatus.MISSING`

```python
MISSING = auto()
```

##### `LiteBuild.build_engine.StateFileStatus.OBSOLETE`

```python
OBSOLETE = auto()
```

#### `LiteBuild.build_engine.StopTokenProtocol`

Bases: <code>[Protocol](#typing.Protocol)</code>

Minimal cooperative-stop contract consumed by the build engine.

**Attributes:**

- [**stop_requested**](#LiteBuild.build_engine.StopTokenProtocol.stop_requested) (<code>[bool](#bool)</code>) – Return whether no additional build steps should be started.

##### `LiteBuild.build_engine.StopTokenProtocol.stop_requested`

```python
stop_requested: bool
```

Return whether no additional build steps should be started.

#### `LiteBuild.build_engine.get_state_file`

```python
get_state_file(config_filepath, profile_name='')
```

Return the canonical state-file path for one config/profile context.

State identity is defined by the canonical absolute path of the LiteBuild
configuration plus the selected profile. A profile-less build uses the
LiteBuild-reserved context name ``_default``.

#### `LiteBuild.build_engine.setup_worker_logger`

```python
setup_worker_logger(logger)
```

Set the process-local logger for a worker process.

### `LiteBuild.build_executor`

**Classes:**

- [**BuildExecutor**](#LiteBuild.build_executor.BuildExecutor) – Execute a build plan, running independent DAG steps in parallel.

#### `LiteBuild.build_executor.BuildExecutor`

```python
BuildExecutor(state_manager, build_state, config, max_workers, stop_token=None)
```

Execute a build plan, running independent DAG steps in parallel.

**Functions:**

- [**execute_plan**](#LiteBuild.build_executor.BuildExecutor.execute_plan) – Execute one profile build plan.

**Attributes:**

- [**build_state**](#LiteBuild.build_executor.BuildExecutor.build_state) – 
- [**config**](#LiteBuild.build_executor.BuildExecutor.config) – 
- [**max_workers**](#LiteBuild.build_executor.BuildExecutor.max_workers) – 
- [**state_manager**](#LiteBuild.build_executor.BuildExecutor.state_manager) – 
- [**stop_token**](#LiteBuild.build_executor.BuildExecutor.stop_token) – 
- [**stopped**](#LiteBuild.build_executor.BuildExecutor.stopped) – 

##### `LiteBuild.build_executor.BuildExecutor.build_state`

```python
build_state = build_state
```

##### `LiteBuild.build_executor.BuildExecutor.config`

```python
config = config
```

##### `LiteBuild.build_executor.BuildExecutor.execute_plan`

```python
execute_plan(plan, logger, status_emitter=None)
```

Execute one profile build plan.

Text output is written through ``BuildLogger``. Structured step state is
emitted independently through ``StatusEmitter``.

Steps within the same DAG generation may execute concurrently. Their
finish messages are therefore emitted in actual completion order rather
than start order.

When a stop token is supplied, a stop request prevents any additional
steps from being dispatched. Already-running steps are allowed to finish.
At most ``max_workers`` futures are submitted at once so undispatched work
remains under LiteBuild's control until a worker slot becomes available.

##### `LiteBuild.build_executor.BuildExecutor.max_workers`

```python
max_workers = max_workers
```

##### `LiteBuild.build_executor.BuildExecutor.state_manager`

```python
state_manager = state_manager
```

##### `LiteBuild.build_executor.BuildExecutor.stop_token`

```python
stop_token = stop_token
```

##### `LiteBuild.build_executor.BuildExecutor.stopped`

```python
stopped = False
```

### `LiteBuild.build_logger`

**Classes:**

- [**BuildLogger**](#LiteBuild.build_logger.BuildLogger) – Human-readable LiteBuild diagnostic logger.
- [**LogLevel**](#LiteBuild.build_logger.LogLevel) – 

**Functions:**

- [**get_logger**](#LiteBuild.build_logger.get_logger) – Return the process-local BuildLogger.
- [**initialize_file_logger_for_worker**](#LiteBuild.build_logger.initialize_file_logger_for_worker) – Create the process-local BuildLogger used by an executor worker.
- [**setup_logger**](#LiteBuild.build_logger.setup_logger) – Set the process-local BuildLogger instance.

**Attributes:**

- [**LINE_SEPARATOR**](#LiteBuild.build_logger.LINE_SEPARATOR) – 

#### `LiteBuild.build_logger.BuildLogger`

```python
BuildLogger(output, log_level=LogLevel.INFO)
```

Human-readable LiteBuild diagnostic logger.

BuildLogger owns the text transcript only. Structured build state is emitted
separately through the status-message protocol.

``log()`` writes one logical log record and terminates it with exactly one
newline. ``write_raw()`` preserves text exactly, including CR/LF, for output
that has already been deliberately normalized/formatted by the command
output layer.

**Functions:**

- [**blank**](#LiteBuild.build_logger.BuildLogger.blank) – Write explicit blank lines as semantic separators.
- [**close**](#LiteBuild.build_logger.BuildLogger.close) – Close the file logger and remove its lock file.
- [**debug**](#LiteBuild.build_logger.BuildLogger.debug) – 
- [**error**](#LiteBuild.build_logger.BuildLogger.error) – Write an error, optionally suppressing the visual severity prefix.
- [**get_worker_init_info**](#LiteBuild.build_logger.BuildLogger.get_worker_init_info) – Return process-pool logger initialization when logging to a file.
- [**info**](#LiteBuild.build_logger.BuildLogger.info) – 
- [**log**](#LiteBuild.build_logger.BuildLogger.log) – Write one record, formatting severity on every nonempty line.
- [**warning**](#LiteBuild.build_logger.BuildLogger.warning) – Write a warning, optionally suppressing the visual severity prefix.
- [**write_raw**](#LiteBuild.build_logger.BuildLogger.write_raw) – Write already-formatted text without changing CR/LF characters.

**Attributes:**

- [**is_file_based**](#LiteBuild.build_logger.BuildLogger.is_file_based) – 
- [**level**](#LiteBuild.build_logger.BuildLogger.level) – 
- [**lock**](#LiteBuild.build_logger.BuildLogger.lock) (<code>[Any](#typing.Any)</code>) – 
- [**lock_file**](#LiteBuild.build_logger.BuildLogger.lock_file) (<code>[Optional](#typing.Optional)[[Path](#pathlib.Path)]</code>) – 
- [**log_file_handle**](#LiteBuild.build_logger.BuildLogger.log_file_handle) (<code>[Any](#typing.Any)</code>) – 
- [**output_target**](#LiteBuild.build_logger.BuildLogger.output_target) – 

##### `LiteBuild.build_logger.BuildLogger.blank`

```python
blank(lines=1, level=LogLevel.INFO)
```

Write explicit blank lines as semantic separators.

##### `LiteBuild.build_logger.BuildLogger.close`

```python
close()
```

Close the file logger and remove its lock file.

The owning application should call this only after all worker processes that
share the log file have stopped. The lock-file name is validated before
deletion as a safeguard against removing an unrelated file.

##### `LiteBuild.build_logger.BuildLogger.debug`

```python
debug(message)
```

##### `LiteBuild.build_logger.BuildLogger.error`

```python
error(message, *, show_level=True)
```

Write an error, optionally suppressing the visual severity prefix.

##### `LiteBuild.build_logger.BuildLogger.get_worker_init_info`

```python
get_worker_init_info()
```

Return process-pool logger initialization when logging to a file.

##### `LiteBuild.build_logger.BuildLogger.info`

```python
info(message)
```

##### `LiteBuild.build_logger.BuildLogger.is_file_based`

```python
is_file_based = isinstance(output, (str, Path))
```

##### `LiteBuild.build_logger.BuildLogger.level`

```python
level = log_level
```

##### `LiteBuild.build_logger.BuildLogger.lock`

```python
lock: Any
```

##### `LiteBuild.build_logger.BuildLogger.lock_file`

```python
lock_file: Optional[Path] = None
```

##### `LiteBuild.build_logger.BuildLogger.log`

```python
log(message, level=LogLevel.INFO, *, show_level=True)
```

Write one record, formatting severity on every nonempty line.

``show_level=False`` retains compatibility with callers that explicitly
suppress visible severity. Use ``write_raw`` for subprocess output.

##### `LiteBuild.build_logger.BuildLogger.log_file_handle`

```python
log_file_handle: Any
```

##### `LiteBuild.build_logger.BuildLogger.output_target`

```python
output_target = output
```

##### `LiteBuild.build_logger.BuildLogger.warning`

```python
warning(message, *, show_level=True)
```

Write a warning, optionally suppressing the visual severity prefix.

##### `LiteBuild.build_logger.BuildLogger.write_raw`

```python
write_raw(text, level=LogLevel.INFO)
```

Write already-formatted text without changing CR/LF characters.

#### `LiteBuild.build_logger.LINE_SEPARATOR`

```python
LINE_SEPARATOR = '    ' + '-' * 48
```

#### `LiteBuild.build_logger.LogLevel`

Bases: <code>[IntEnum](#enum.IntEnum)</code>

**Attributes:**

- [**DEBUG**](#LiteBuild.build_logger.LogLevel.DEBUG) – 
- [**ERROR**](#LiteBuild.build_logger.LogLevel.ERROR) – 
- [**INFO**](#LiteBuild.build_logger.LogLevel.INFO) – 
- [**WARNING**](#LiteBuild.build_logger.LogLevel.WARNING) – 

##### `LiteBuild.build_logger.LogLevel.DEBUG`

```python
DEBUG = 10
```

##### `LiteBuild.build_logger.LogLevel.ERROR`

```python
ERROR = 40
```

##### `LiteBuild.build_logger.LogLevel.INFO`

```python
INFO = 20
```

##### `LiteBuild.build_logger.LogLevel.WARNING`

```python
WARNING = 30
```

#### `LiteBuild.build_logger.get_logger`

```python
get_logger()
```

Return the process-local BuildLogger.

#### `LiteBuild.build_logger.initialize_file_logger_for_worker`

```python
initialize_file_logger_for_worker(log_file_path_str, log_level_name)
```

Create the process-local BuildLogger used by an executor worker.

#### `LiteBuild.build_logger.setup_logger`

```python
setup_logger(logger)
```

Set the process-local BuildLogger instance.

### `LiteBuild.build_manifest`

Serialize LiteBuild's resolved workflow as a stable, profile-scoped YAML build manifest.

It consumes the resolved command map created by BuildPlanner.

**Classes:**

- [**BuildManifest**](#LiteBuild.build_manifest.BuildManifest) – Create a deterministic manifest and atomically update it only if changed.

#### `LiteBuild.build_manifest.BuildManifest`

Create a deterministic manifest and atomically update it only if changed.

**Functions:**

- [**serialize**](#LiteBuild.build_manifest.BuildManifest.serialize) – Return stable YAML using existing resolved inputs and named requires.
- [**write_if_changed**](#LiteBuild.build_manifest.BuildManifest.write_if_changed) – Return 'Created', 'Updated', or 'Unchanged'; preserve mtime if identical.

##### `LiteBuild.build_manifest.BuildManifest.serialize`

```python
serialize(*, path, resolved_workflow, project_root)
```

Return stable YAML using existing resolved inputs and named requires.

##### `LiteBuild.build_manifest.BuildManifest.write_if_changed`

```python
write_if_changed(*, path, resolved_workflow, project_root)
```

Return 'Created', 'Updated', or 'Unchanged'; preserve mtime if identical.

### `LiteBuild.build_planner`

**Classes:**

- [**BuildPlanner**](#LiteBuild.build_planner.BuildPlanner) – Configure profiles that share a build workflow.
- [**PlanTimingEstimate**](#LiteBuild.build_planner.PlanTimingEstimate) – Historical timing for the scheduled work in one profile build.
- [**ResolvedWorkflow**](#LiteBuild.build_planner.ResolvedWorkflow) – One profile's resolved commands, execution graph, and variable context.

#### `LiteBuild.build_planner.BuildPlanner`

```python
BuildPlanner(config, build_state, *, diagnose_rebuild=True, state_file_path=None)
```

Configure profiles that share a build workflow.

Each profile may supply different source files, directory settings,
variables and command options without duplicating the workflow.

<details class="technical" open markdown="1">
<summary>Technical</summary>

Analyze per-context workflow state and produce an incremental build plan.

</details>

<details class="configuration" open markdown="1">
<summary>Configuration</summary>

DIR: Optional profile directory overrides. The schema accepts INPUT
    here, which replaces the global input directory for this profile.
INPUT_FILES: List of input paths for the profile. Relative paths are
    joined to the resolved DIR.INPUT when set; absolute paths remain
    absolute. Bind the collection using ``{INPUT_FILES}`` as the
    complete value of a workflow INPUTS entry.
VARS: Profile-specific values overriding matching global VARS names.
    Other global variables remain available.

</details>

**Functions:**

- [**get_suggestion**](#LiteBuild.build_planner.BuildPlanner.get_suggestion) – Return a 'Did you mean ...?' hint for a close match.
- [**plan_build**](#LiteBuild.build_planner.BuildPlanner.plan_build) – Create the incremental build plan, optionally reusing resolved data.
- [**resolve_workflow**](#LiteBuild.build_planner.BuildPlanner.resolve_workflow) – Resolve one workflow without freshness checks or filesystem writes.

**Attributes:**

- [**build_state**](#LiteBuild.build_planner.BuildPlanner.build_state) – 
- [**config**](#LiteBuild.build_planner.BuildPlanner.config) – 
- [**diagnose_rebuild**](#LiteBuild.build_planner.BuildPlanner.diagnose_rebuild) – 
- [**logger**](#LiteBuild.build_planner.BuildPlanner.logger) – 
- [**state_file_path**](#LiteBuild.build_planner.BuildPlanner.state_file_path) – 
- [**timing_estimate**](#LiteBuild.build_planner.BuildPlanner.timing_estimate) – 

``BuildEngine`` owns state-file loading and validation. The same in-memory
state dictionary is subsequently handed to ``BuildExecutor``; the planner
treats it as read-only.

##### `LiteBuild.build_planner.BuildPlanner.build_state`

```python
build_state = build_state
```

##### `LiteBuild.build_planner.BuildPlanner.config`

```python
config = config
```

##### `LiteBuild.build_planner.BuildPlanner.diagnose_rebuild`

```python
diagnose_rebuild = diagnose_rebuild
```

##### `LiteBuild.build_planner.BuildPlanner.get_suggestion`

```python
get_suggestion(invalid_key, valid_options)
```

Return a 'Did you mean ...?' hint for a close match.

##### `LiteBuild.build_planner.BuildPlanner.logger`

```python
logger = get_logger()
```

##### `LiteBuild.build_planner.BuildPlanner.plan_build`

```python
plan_build(profile_name, final_step_name=None, force_rebuild=False, *, resolved_workflow=None)
```

Create the incremental build plan, optionally reusing resolved data.

##### `LiteBuild.build_planner.BuildPlanner.resolve_workflow`

```python
resolve_workflow(profile_name, final_step_name=None)
```

Resolve one workflow without freshness checks or filesystem writes.

The returned data can be consumed by manifest generation and then
reused by plan_build(). Provenance policy and freshness validation
remain part of planning, rather than this resolution-only operation.

##### `LiteBuild.build_planner.BuildPlanner.state_file_path`

```python
state_file_path = os.fspath(state_file_path) if state_file_path is not None else None
```

##### `LiteBuild.build_planner.BuildPlanner.timing_estimate`

```python
timing_estimate = PlanTimingEstimate('steps', None)
```

#### `LiteBuild.build_planner.PlanTimingEstimate`

```python
PlanTimingEstimate(mode, estimated_total_s, missing_steps=())
```

Historical timing for the scheduled work in one profile build.

`estimated_total_s` is present only in time-based mode. The estimate is
intentionally the sum of the last successful durations, without predicting
parallel speedup. A missing/invalid duration selects step-count fallback.

**Attributes:**

- [**estimated_total_s**](#LiteBuild.build_planner.PlanTimingEstimate.estimated_total_s) (<code>[float](#float) | None</code>) – 
- [**missing_steps**](#LiteBuild.build_planner.PlanTimingEstimate.missing_steps) (<code>[tuple](#tuple)[[str](#str), ...]</code>) – 
- [**mode**](#LiteBuild.build_planner.PlanTimingEstimate.mode) (<code>[str](#str)</code>) – 

##### `LiteBuild.build_planner.PlanTimingEstimate.estimated_total_s`

```python
estimated_total_s: float | None
```

##### `LiteBuild.build_planner.PlanTimingEstimate.missing_steps`

```python
missing_steps: tuple[str, ...] = ()
```

##### `LiteBuild.build_planner.PlanTimingEstimate.mode`

```python
mode: str
```

#### `LiteBuild.build_planner.ResolvedWorkflow`

```python
ResolvedWorkflow(profile_name, final_step_name, command_map, execution_graph, context)
```

One profile's resolved commands, execution graph, and variable context.

Constructed before freshness checks. Pass the same object into plan_build()
to avoid generating commands or resolving templates a second time.

**Attributes:**

- [**command_map**](#LiteBuild.build_planner.ResolvedWorkflow.command_map) (<code>[Dict](#typing.Dict)</code>) – 
- [**context**](#LiteBuild.build_planner.ResolvedWorkflow.context) (<code>[Dict](#typing.Dict)</code>) – 
- [**execution_graph**](#LiteBuild.build_planner.ResolvedWorkflow.execution_graph) (<code>[DiGraph](#networkx.DiGraph)</code>) – 
- [**final_step_name**](#LiteBuild.build_planner.ResolvedWorkflow.final_step_name) (<code>[str](#str) | None</code>) – 
- [**profile_name**](#LiteBuild.build_planner.ResolvedWorkflow.profile_name) (<code>[str](#str)</code>) – 

##### `LiteBuild.build_planner.ResolvedWorkflow.command_map`

```python
command_map: Dict
```

##### `LiteBuild.build_planner.ResolvedWorkflow.context`

```python
context: Dict
```

##### `LiteBuild.build_planner.ResolvedWorkflow.execution_graph`

```python
execution_graph: nx.DiGraph
```

##### `LiteBuild.build_planner.ResolvedWorkflow.final_step_name`

```python
final_step_name: str | None
```

##### `LiteBuild.build_planner.ResolvedWorkflow.profile_name`

```python
profile_name: str
```

### `LiteBuild.build_reporter`

**Classes:**

- [**BuildReporter**](#LiteBuild.build_reporter.BuildReporter) – Describe the configured LiteBuild workflow without executing its steps.

**Attributes:**

- [**LOGGER**](#LiteBuild.build_reporter.LOGGER) – 
- [**ReportWriter**](#LiteBuild.build_reporter.ReportWriter) – 

#### `LiteBuild.build_reporter.BuildReporter`

```python
BuildReporter(config)
```

Describe the configured LiteBuild workflow without executing its steps.

DOCS provides optional report-only metadata. It does not alter execution
order, dependencies, source paths or freshness checks.

<details class="configuration" open markdown="1">
<summary>Configuration</summary>

GROUPS: Named workflow documentation groups. Mapping order controls
    presentation; groups are not sequential execution phases.
DESCRIPTION: Optional nonempty explanation of a documentation group's
    responsibility in the workflow report.
RENDER_DOC: Optional reference to separate render-process documentation,
    displayed in the workflow report.

</details>

**Functions:**

- [**describe_workflow**](#LiteBuild.build_reporter.BuildReporter.describe_workflow) – Generates a workflow report in the requested format ('markdown' or 'html').
- [**generate_mermaid_diagram**](#LiteBuild.build_reporter.BuildReporter.generate_mermaid_diagram) – Creates a fenced Mermaid block for Markdown compatibility.

**Attributes:**

- [**config**](#LiteBuild.build_reporter.BuildReporter.config) – 

##### `LiteBuild.build_reporter.BuildReporter.config`

```python
config = config
```

##### `LiteBuild.build_reporter.BuildReporter.describe_workflow`

```python
describe_workflow(profile_name, output_format)
```

Generates a workflow report in the requested format ('markdown' or 'html').

##### `LiteBuild.build_reporter.BuildReporter.generate_mermaid_diagram`

```python
generate_mermaid_diagram(graph)
```

Creates a fenced Mermaid block for Markdown compatibility.

#### `LiteBuild.build_reporter.LOGGER`

```python
LOGGER = logging.getLogger(__name__)
```

#### `LiteBuild.build_reporter.ReportWriter`

```python
ReportWriter = Union[MarkdownWriter, HtmlWriter]
```

### `LiteBuild.build_util`

**Classes:**

- [**StatusCode**](#LiteBuild.build_util.StatusCode) – Defined status-update state values.
- [**StatusContext**](#LiteBuild.build_util.StatusContext) – Defined status-update context values.
- [**StatusMessage**](#LiteBuild.build_util.StatusMessage) – 

#### `LiteBuild.build_util.StatusCode`

Defined status-update state values.

**Attributes:**

- [**DONE**](#LiteBuild.build_util.StatusCode.DONE) (<code>[Final](#typing.Final)[[str](#str)]</code>) – 
- [**ERROR**](#LiteBuild.build_util.StatusCode.ERROR) (<code>[Final](#typing.Final)[[str](#str)]</code>) – 
- [**SKIPPED**](#LiteBuild.build_util.StatusCode.SKIPPED) (<code>[Final](#typing.Final)[[str](#str)]</code>) – 
- [**STARTED**](#LiteBuild.build_util.StatusCode.STARTED) (<code>[Final](#typing.Final)[[str](#str)]</code>) – 

##### `LiteBuild.build_util.StatusCode.DONE`

```python
DONE: Final[str] = 'done'
```

##### `LiteBuild.build_util.StatusCode.ERROR`

```python
ERROR: Final[str] = 'error'
```

##### `LiteBuild.build_util.StatusCode.SKIPPED`

```python
SKIPPED: Final[str] = 'skipped'
```

##### `LiteBuild.build_util.StatusCode.STARTED`

```python
STARTED: Final[str] = 'started'
```

#### `LiteBuild.build_util.StatusContext`

Defined status-update context values.

**Attributes:**

- [**PROFILE**](#LiteBuild.build_util.StatusContext.PROFILE) (<code>[Final](#typing.Final)[[str](#str)]</code>) – 
- [**STEP**](#LiteBuild.build_util.StatusContext.STEP) (<code>[Final](#typing.Final)[[str](#str)]</code>) – 

##### `LiteBuild.build_util.StatusContext.PROFILE`

```python
PROFILE: Final[str] = 'profile'
```

##### `LiteBuild.build_util.StatusContext.STEP`

```python
STEP: Final[str] = 'step'
```

#### `LiteBuild.build_util.StatusMessage`

```python
StatusMessage(context_type, current_task, total, status_code)
```

**Functions:**

- [**profile**](#LiteBuild.build_util.StatusMessage.profile) – 
- [**step**](#LiteBuild.build_util.StatusMessage.step) – 

**Attributes:**

- [**context_type**](#LiteBuild.build_util.StatusMessage.context_type) (<code>[str](#str)</code>) – 
- [**current_task**](#LiteBuild.build_util.StatusMessage.current_task) (<code>[int](#int)</code>) – 
- [**status_code**](#LiteBuild.build_util.StatusMessage.status_code) (<code>[str](#str)</code>) – 
- [**total**](#LiteBuild.build_util.StatusMessage.total) (<code>[int](#int)</code>) – 

##### `LiteBuild.build_util.StatusMessage.context_type`

```python
context_type: str
```

##### `LiteBuild.build_util.StatusMessage.current_task`

```python
current_task: int
```

##### `LiteBuild.build_util.StatusMessage.profile`

```python
profile(current_task, total, status_code)
```

##### `LiteBuild.build_util.StatusMessage.status_code`

```python
status_code: str
```

##### `LiteBuild.build_util.StatusMessage.step`

```python
step(current_task, total, status_code)
```

##### `LiteBuild.build_util.StatusMessage.total`

```python
total: int
```

### `LiteBuild.build_workers`

**Classes:**

- [**BuildGroupWorker**](#LiteBuild.build_workers.BuildGroupWorker) – Qt worker for a sequential LiteBuild profile-group build.
- [**BuildWorker**](#LiteBuild.build_workers.BuildWorker) – Qt worker for one LiteBuild profile or explicit workflow target.

#### `LiteBuild.build_workers.BuildGroupWorker`

```python
BuildGroupWorker(config_path, group_name, cli_vars=None)
```

Bases: <code>[QObject](#PySide6.QtCore.QObject)</code>

Qt worker for a sequential LiteBuild profile-group build.

**Functions:**

- [**run**](#LiteBuild.build_workers.BuildGroupWorker.run) – Run all group profiles sequentially with one text log and status stream.

**Attributes:**

- [**cli_vars**](#LiteBuild.build_workers.BuildGroupWorker.cli_vars) – 
- [**config_path**](#LiteBuild.build_workers.BuildGroupWorker.config_path) – 
- [**error**](#LiteBuild.build_workers.BuildGroupWorker.error) – 
- [**finished**](#LiteBuild.build_workers.BuildGroupWorker.finished) – 
- [**group_name**](#LiteBuild.build_workers.BuildGroupWorker.group_name) – 
- [**log_message**](#LiteBuild.build_workers.BuildGroupWorker.log_message) – 
- [**status_signal**](#LiteBuild.build_workers.BuildGroupWorker.status_signal) – 

##### `LiteBuild.build_workers.BuildGroupWorker.cli_vars`

```python
cli_vars = cli_vars
```

##### `LiteBuild.build_workers.BuildGroupWorker.config_path`

```python
config_path = config_path
```

##### `LiteBuild.build_workers.BuildGroupWorker.error`

```python
error = Signal(Exception)
```

##### `LiteBuild.build_workers.BuildGroupWorker.finished`

```python
finished = Signal()
```

##### `LiteBuild.build_workers.BuildGroupWorker.group_name`

```python
group_name = group_name
```

##### `LiteBuild.build_workers.BuildGroupWorker.log_message`

```python
log_message = Signal(str)
```

##### `LiteBuild.build_workers.BuildGroupWorker.run`

```python
run()
```

Run all group profiles sequentially with one text log and status stream.

##### `LiteBuild.build_workers.BuildGroupWorker.status_signal`

```python
status_signal = Signal(object)
```

#### `LiteBuild.build_workers.BuildWorker`

```python
BuildWorker(config_path, profile_name, cli_vars=None, step_name=None)
```

Bases: <code>[QObject](#PySide6.QtCore.QObject)</code>

Qt worker for one LiteBuild profile or explicit workflow target.

**Functions:**

- [**run**](#LiteBuild.build_workers.BuildWorker.run) – Run one build while independently relaying text and structured status.

**Attributes:**

- [**cli_vars**](#LiteBuild.build_workers.BuildWorker.cli_vars) – 
- [**config_path**](#LiteBuild.build_workers.BuildWorker.config_path) – 
- [**error**](#LiteBuild.build_workers.BuildWorker.error) – 
- [**finished**](#LiteBuild.build_workers.BuildWorker.finished) – 
- [**log_message**](#LiteBuild.build_workers.BuildWorker.log_message) – 
- [**profile_name**](#LiteBuild.build_workers.BuildWorker.profile_name) – 
- [**status_signal**](#LiteBuild.build_workers.BuildWorker.status_signal) – 
- [**step_name**](#LiteBuild.build_workers.BuildWorker.step_name) – 

##### `LiteBuild.build_workers.BuildWorker.cli_vars`

```python
cli_vars = cli_vars
```

##### `LiteBuild.build_workers.BuildWorker.config_path`

```python
config_path = config_path
```

##### `LiteBuild.build_workers.BuildWorker.error`

```python
error = Signal(Exception)
```

##### `LiteBuild.build_workers.BuildWorker.finished`

```python
finished = Signal()
```

##### `LiteBuild.build_workers.BuildWorker.log_message`

```python
log_message = Signal(str)
```

##### `LiteBuild.build_workers.BuildWorker.profile_name`

```python
profile_name = profile_name
```

##### `LiteBuild.build_workers.BuildWorker.run`

```python
run()
```

Run one build while independently relaying text and structured status.

##### `LiteBuild.build_workers.BuildWorker.status_signal`

```python
status_signal = Signal(object)
```

##### `LiteBuild.build_workers.BuildWorker.step_name`

```python
step_name = step_name
```

### `LiteBuild.command_generator`

**Classes:**

- [**CommandGenerator**](#LiteBuild.command_generator.CommandGenerator) – Configure the command that runs a workflow step.

#### `LiteBuild.command_generator.CommandGenerator`

```python
CommandGenerator(parameters_config, profile_config)
```

Configure the command that runs a workflow step.

Use command templates to reference input files, outputs and parameters.
Declared inputs may also be used solely to determine when a step needs
rebuilding, without being passed to the command.

<details class="technical" open markdown="1">
<summary>Technical</summary>

Resolve LiteBuild workflow configuration into executable command specs.

Command generation is intentionally quiet during normal operation. Invalid
configuration or unresolved templates raise descriptive exceptions so the
orchestration layer can log the failure once. The one non-fatal validation
case is when declared inputs are used only for dependency/freshness tracking
and are not consumed by the command string.

</details>

<details class="configuration" open markdown="1">
<summary>Configuration</summary>

PARAMETERS: Command options keyed by their exact switch names without
    the leading dash. Top-level defaults are overridden by profile
    options, then by WORKFLOW step options. Null omits an option;
    normally true emits a flag, false omits it, and lists repeat the
    flag for each value. UNQUOTED_PARAMS overrides normal formatting.
COMMAND: Required shell command template. Include ``{OUTPUT}`` and,
    when parameters are defined, ``{PARAMETERS}``. Named scalar INPUTS
    and REQUIRES references and OUTPUT are automatically shell-quoted;
    do not wrap these placeholders in additional quotes. Ordinary
    namespace substitutions are raw text and may require quoting.
DASH: Prefix for parameter switch names, default ``-``. Set to ``--``
    for commands that use long options.
UNQUOTED_PARAMS: List of parameter names whose values are inserted as
    raw shell text instead of normal quoting and flag formatting.
    Use only when the command deliberately requires multiple tokens.
INPUT_STYLE: Formatting for input file collections: positional
    (default) or switch. Scalar named references are unaffected.
INPUT_SWITCH_NAME: Required switch name when INPUT_STYLE is switch;
    emitted before each file in a collection.
INPUT_QUOTED: Shell-quote each file in an input collection; defaults
    to true. Does not change automatic quoting of scalar references.
NO_INPUTS: Suppress the warning for declared external inputs not
    referenced in COMMAND. Declared inputs still affect freshness.

</details>

**Classes:**

- [**SafeFormatter**](#LiteBuild.command_generator.CommandGenerator.SafeFormatter) – A dict subclass that returns the key itself if the key is missing.

**Functions:**

- [**generate_for_node**](#LiteBuild.command_generator.CommandGenerator.generate_for_node) – 

**Attributes:**

- [**logger**](#LiteBuild.command_generator.CommandGenerator.logger) – 
- [**parameters_config**](#LiteBuild.command_generator.CommandGenerator.parameters_config) – 
- [**profile_config**](#LiteBuild.command_generator.CommandGenerator.profile_config) – 

##### `LiteBuild.command_generator.CommandGenerator.SafeFormatter`

Bases: <code>[dict](#dict)</code>

A dict subclass that returns the key itself if the key is missing.

##### `LiteBuild.command_generator.CommandGenerator.generate_for_node`

```python
generate_for_node(node_name, node_data, context, resolved_outputs)
```

##### `LiteBuild.command_generator.CommandGenerator.logger`

```python
logger = get_logger()
```

##### `LiteBuild.command_generator.CommandGenerator.parameters_config`

```python
parameters_config = parameters_config
```

##### `LiteBuild.command_generator.CommandGenerator.profile_config`

```python
profile_config = profile_config
```

### `LiteBuild.common`

**Classes:**

- [**BuildPlan**](#LiteBuild.common.BuildPlan) – The complete incremental execution plan for one profile.
- [**BuildStep**](#LiteBuild.common.BuildStep) – A resolved workflow step and LiteBuild's reason for its planned state.
- [**ReasonCode**](#LiteBuild.common.ReasonCode) – Reason LiteBuild selected a step for execution or considered it current.

#### `LiteBuild.common.BuildPlan`

Bases: <code>[NamedTuple](#typing.NamedTuple)</code>

The complete incremental execution plan for one profile.

**Attributes:**

- [**command_map**](#LiteBuild.common.BuildPlan.command_map) (<code>[Dict](#typing.Dict)</code>) – 
- [**execution_graph**](#LiteBuild.common.BuildPlan.execution_graph) (<code>[DiGraph](#networkx.DiGraph)</code>) – 
- [**steps_to_run**](#LiteBuild.common.BuildPlan.steps_to_run) (<code>[List](#typing.List)[[BuildStep](#LiteBuild.common.BuildStep)]</code>) – 
- [**steps_to_skip**](#LiteBuild.common.BuildPlan.steps_to_skip) (<code>[List](#typing.List)[[BuildStep](#LiteBuild.common.BuildStep)]</code>) – 

##### `LiteBuild.common.BuildPlan.command_map`

```python
command_map: Dict
```

##### `LiteBuild.common.BuildPlan.execution_graph`

```python
execution_graph: nx.DiGraph
```

##### `LiteBuild.common.BuildPlan.steps_to_run`

```python
steps_to_run: List[BuildStep]
```

##### `LiteBuild.common.BuildPlan.steps_to_skip`

```python
steps_to_skip: List[BuildStep]
```

#### `LiteBuild.common.BuildStep`

```python
BuildStep(node_name, description, command, reason_code, context)
```

A resolved workflow step and LiteBuild's reason for its planned state.

**Attributes:**

- [**command**](#LiteBuild.common.BuildStep.command) (<code>[Dict](#typing.Dict)</code>) – 
- [**context**](#LiteBuild.common.BuildStep.context) (<code>[str](#str)</code>) – 
- [**description**](#LiteBuild.common.BuildStep.description) (<code>[str](#str)</code>) – 
- [**node_name**](#LiteBuild.common.BuildStep.node_name) (<code>[str](#str)</code>) – 
- [**reason_code**](#LiteBuild.common.BuildStep.reason_code) (<code>[ReasonCode](#LiteBuild.common.ReasonCode)</code>) – 

##### `LiteBuild.common.BuildStep.command`

```python
command: Dict
```

##### `LiteBuild.common.BuildStep.context`

```python
context: str
```

##### `LiteBuild.common.BuildStep.description`

```python
description: str
```

##### `LiteBuild.common.BuildStep.node_name`

```python
node_name: str
```

##### `LiteBuild.common.BuildStep.reason_code`

```python
reason_code: ReasonCode
```

#### `LiteBuild.common.ReasonCode`

Bases: <code>[Enum](#enum.Enum)</code>

Reason LiteBuild selected a step for execution or considered it current.

**Functions:**

- [**status_text**](#LiteBuild.common.ReasonCode.status_text) – Return the canonical human-readable reason for status/log output.

**Attributes:**

- [**COMMAND_CHANGED**](#LiteBuild.common.ReasonCode.COMMAND_CHANGED) – 
- [**FORCED**](#LiteBuild.common.ReasonCode.FORCED) – 
- [**INPUTS_CHANGED**](#LiteBuild.common.ReasonCode.INPUTS_CHANGED) – 
- [**MISSING_INPUT**](#LiteBuild.common.ReasonCode.MISSING_INPUT) – 
- [**MISSING_OUTPUT**](#LiteBuild.common.ReasonCode.MISSING_OUTPUT) – 
- [**NEWER_INPUT**](#LiteBuild.common.ReasonCode.NEWER_INPUT) – 
- [**OUTPUT_CHANGED**](#LiteBuild.common.ReasonCode.OUTPUT_CHANGED) – 
- [**PARAMS_CHANGED**](#LiteBuild.common.ReasonCode.PARAMS_CHANGED) – 
- [**STALE_TARGET**](#LiteBuild.common.ReasonCode.STALE_TARGET) – 
- [**UP_TO_DATE**](#LiteBuild.common.ReasonCode.UP_TO_DATE) – 
- [**code**](#LiteBuild.common.ReasonCode.code) (<code>[int](#int)</code>) – 
- [**description**](#LiteBuild.common.ReasonCode.description) (<code>[str](#str)</code>) – Canonical human-readable reason template.

##### `LiteBuild.common.ReasonCode.COMMAND_CHANGED`

```python
COMMAND_CHANGED = (3, 'Command changed')
```

##### `LiteBuild.common.ReasonCode.FORCED`

```python
FORCED = (9, 'Forced rebuild')
```

##### `LiteBuild.common.ReasonCode.INPUTS_CHANGED`

```python
INPUTS_CHANGED = (4, 'Input file list changed')
```

##### `LiteBuild.common.ReasonCode.MISSING_INPUT`

```python
MISSING_INPUT = (7, "Input '{context}' is missing")
```

##### `LiteBuild.common.ReasonCode.MISSING_OUTPUT`

```python
MISSING_OUTPUT = (1, 'Creating output')
```

##### `LiteBuild.common.ReasonCode.NEWER_INPUT`

```python
NEWER_INPUT = (6, "Newer input: '{context}'")
```

##### `LiteBuild.common.ReasonCode.OUTPUT_CHANGED`

```python
OUTPUT_CHANGED = (10, 'Output path changed')
```

##### `LiteBuild.common.ReasonCode.PARAMS_CHANGED`

```python
PARAMS_CHANGED = (5, 'Parameters changed')
```

##### `LiteBuild.common.ReasonCode.STALE_TARGET`

```python
STALE_TARGET = (8, 'Upstream requirement ran')
```

##### `LiteBuild.common.ReasonCode.UP_TO_DATE`

```python
UP_TO_DATE = (0, 'Up to date')
```

##### `LiteBuild.common.ReasonCode.code`

```python
code: int
```

##### `LiteBuild.common.ReasonCode.description`

```python
description: str
```

Canonical human-readable reason template.

##### `LiteBuild.common.ReasonCode.status_text`

```python
status_text(context='')
```

Return the canonical human-readable reason for status/log output.

### `LiteBuild.config_loader`

**Functions:**

- [**load_litebuild_config**](#LiteBuild.config_loader.load_litebuild_config) – Load, validate, and normalize a LiteBuild configuration file.

#### `LiteBuild.config_loader.load_litebuild_config`

```python
load_litebuild_config(config_filepath)
```

Load, validate, and normalize a LiteBuild configuration file.

This is a project-specific wrapper around the generic ``ConfigLoader``. It
supplies LiteBuild's schema and validator and returns normalized
configuration with schema defaults applied.

The loader performs no direct logging. File and validation failures are
allowed to propagate to the calling layer, which owns presentation and
diagnostic logging.

**Parameters:**

- **config_filepath** (<code>[str](#str) | [Path](#pathlib.Path)</code>) – Path to the LiteBuild YAML configuration file.

**Returns:**

- <code>[dict](#dict)</code> – The validated and normalized configuration dictionary.

**Raises:**

- <code>[FileNotFoundError](#FileNotFoundError)</code> – If the configuration file does not exist.
- <code>[ValueError](#ValueError)</code> – If configuration validation fails.

### `LiteBuild.dependency_graph`

**Classes:**

- [**DependencyGraph**](#LiteBuild.dependency_graph.DependencyGraph) – Define dependencies between workflow steps.

#### `LiteBuild.dependency_graph.DependencyGraph`

```python
DependencyGraph(pipeline_config)
```

Define dependencies between workflow steps.

Declare which files a step reads, which earlier steps must finish first,
and where its output is written. LiteBuild uses these relationships to
determine execution order and which steps need rebuilding.

<details class="technical" open markdown="1">
<summary>Technical</summary>

Construct and query LiteBuild's workflow dependency DAG.

This component performs no direct logging. Invalid workflow structure is
reported by raising descriptive exceptions for the planner/orchestration
layer to handle.

</details>

<details class="configuration" open markdown="1">
<summary>Configuration</summary>

DESCRIPTION: Optional explanation of the step's purpose for reports.
ENABLED: Include this step in the dependency graph; defaults to true.
    A required producer cannot be disabled while its consumer remains
    enabled.
INPUTS: Mapping of lowercase aliases to external file path templates.
    Use the entire value ``{INPUT_FILES}`` to bind the profile's file
    collection. All declared inputs participate in freshness checks.
REQUIRES: Mapping of lowercase semantic aliases to exact WORKFLOW
    producer step IDs. Each producer's output becomes an input and
    dependency of this step. Use ``{REQUIRES.alias}`` in the command.
OUTPUT: Required output path template for the step. The resolved path
    is used for freshness checks and downstream dependencies.
RULE: Required command-generation settings; defines the executable
    template and formatting of arguments.

</details>

**Functions:**

- [**get_build_order**](#LiteBuild.dependency_graph.DependencyGraph.get_build_order) – Return nodes in topological execution order.
- [**get_execution_subgraph**](#LiteBuild.dependency_graph.DependencyGraph.get_execution_subgraph) – Return the DAG required to build through ``final_step_name``.

##### `LiteBuild.dependency_graph.DependencyGraph.get_build_order`

```python
get_build_order(graph)
```

Return nodes in topological execution order.

##### `LiteBuild.dependency_graph.DependencyGraph.get_execution_subgraph`

```python
get_execution_subgraph(final_step_name=None)
```

Return the DAG required to build through ``final_step_name``.

### `LiteBuild.html_writer`

**Classes:**

- [**HtmlWriter**](#LiteBuild.html_writer.HtmlWriter) – Builds a self-contained HTML5 document using the same writer API.

#### `LiteBuild.html_writer.HtmlWriter`

```python
HtmlWriter(title='Workflow Report')
```

Builds a self-contained HTML5 document using the same writer API.

**Functions:**

- [**blockquote**](#LiteBuild.html_writer.HtmlWriter.blockquote) – 
- [**bold**](#LiteBuild.html_writer.HtmlWriter.bold) – 
- [**bullet_list**](#LiteBuild.html_writer.HtmlWriter.bullet_list) – 
- [**code**](#LiteBuild.html_writer.HtmlWriter.code) – 
- [**code_block**](#LiteBuild.html_writer.HtmlWriter.code_block) – 
- [**header**](#LiteBuild.html_writer.HtmlWriter.header) – 
- [**horizontal_rule**](#LiteBuild.html_writer.HtmlWriter.horizontal_rule) – 
- [**italic**](#LiteBuild.html_writer.HtmlWriter.italic) – 
- [**line**](#LiteBuild.html_writer.HtmlWriter.line) – 
- [**mermaid_diagram**](#LiteBuild.html_writer.HtmlWriter.mermaid_diagram) – 
- [**paragraph**](#LiteBuild.html_writer.HtmlWriter.paragraph) – 
- [**render**](#LiteBuild.html_writer.HtmlWriter.render) – 

##### `LiteBuild.html_writer.HtmlWriter.blockquote`

```python
blockquote(text)
```

##### `LiteBuild.html_writer.HtmlWriter.bold`

```python
bold(*parts)
```

##### `LiteBuild.html_writer.HtmlWriter.bullet_list`

```python
bullet_list(items)
```

##### `LiteBuild.html_writer.HtmlWriter.code`

```python
code(text)
```

##### `LiteBuild.html_writer.HtmlWriter.code_block`

```python
code_block(code, language='')
```

##### `LiteBuild.html_writer.HtmlWriter.header`

```python
header(level, text)
```

##### `LiteBuild.html_writer.HtmlWriter.horizontal_rule`

```python
horizontal_rule()
```

##### `LiteBuild.html_writer.HtmlWriter.italic`

```python
italic(*parts)
```

##### `LiteBuild.html_writer.HtmlWriter.line`

```python
line(*parts)
```

##### `LiteBuild.html_writer.HtmlWriter.mermaid_diagram`

```python
mermaid_diagram(diagram)
```

##### `LiteBuild.html_writer.HtmlWriter.paragraph`

```python
paragraph(*parts)
```

##### `LiteBuild.html_writer.HtmlWriter.render`

```python
render()
```

### `LiteBuild.lite_build_controller`

**Classes:**

- [**LiteBuildController**](#LiteBuild.lite_build_controller.LiteBuildController) – Non-GUI controller connecting LiteBuild workers to the application UI.

#### `LiteBuild.lite_build_controller.LiteBuildController`

```python
LiteBuildController(config_name, parent=None)
```

Bases: <code>[QObject](#PySide6.QtCore.QObject)</code>

Non-GUI controller connecting LiteBuild workers to the application UI.

The controller does not interpret build logging or structured status. It
relays the two channels independently:

- ``log_received`` carries human-readable diagnostic text chunks.
- ``status_update`` carries typed LiteBuild status-message objects.

Build semantics and message formatting remain owned by LiteBuild.

**Functions:**

- [**describe_workflow**](#LiteBuild.lite_build_controller.LiteBuildController.describe_workflow) – Generate documentation in the format specified by the target filename.
- [**get_group_list**](#LiteBuild.lite_build_controller.LiteBuildController.get_group_list) – 
- [**get_profile_list**](#LiteBuild.lite_build_controller.LiteBuildController.get_profile_list) – 
- [**has_profile**](#LiteBuild.lite_build_controller.LiteBuildController.has_profile) – Return whether the configured LiteBuild project defines a profile.
- [**is_running**](#LiteBuild.lite_build_controller.LiteBuildController.is_running) – Return whether a LiteBuild worker thread is currently active.
- [**parse_vars**](#LiteBuild.lite_build_controller.LiteBuildController.parse_vars) – Parse space-separated ``KEY=value`` command-line overrides.
- [**start_build**](#LiteBuild.lite_build_controller.LiteBuildController.start_build) – Start a LiteBuild worker and relay its independent output channels.

**Attributes:**

- [**build_error**](#LiteBuild.lite_build_controller.LiteBuildController.build_error) – 
- [**build_finished**](#LiteBuild.lite_build_controller.LiteBuildController.build_finished) – 
- [**build_started**](#LiteBuild.lite_build_controller.LiteBuildController.build_started) – 
- [**config_dir**](#LiteBuild.lite_build_controller.LiteBuildController.config_dir) (<code>[Path](#pathlib.Path)</code>) – Return the project configuration directory defined by LiteBuild.
- [**log_received**](#LiteBuild.lite_build_controller.LiteBuildController.log_received) – 
- [**status_update**](#LiteBuild.lite_build_controller.LiteBuildController.status_update) – 

##### `LiteBuild.lite_build_controller.LiteBuildController.build_error`

```python
build_error = Signal(str)
```

##### `LiteBuild.lite_build_controller.LiteBuildController.build_finished`

```python
build_finished = Signal()
```

##### `LiteBuild.lite_build_controller.LiteBuildController.build_started`

```python
build_started = Signal()
```

##### `LiteBuild.lite_build_controller.LiteBuildController.config_dir`

```python
config_dir: Path
```

Return the project configuration directory defined by LiteBuild.

DIR.CONFIG is a required project-level contract. Applications such as
LandWeaver and GeoVectorWeaver should use this property when binding
editors to build configuration files so the UI and workflow operate on
the same authored project state.

##### `LiteBuild.lite_build_controller.LiteBuildController.describe_workflow`

```python
describe_workflow(profile_name, cli_vars, output_path=None)
```

Generate documentation in the format specified by the target filename.

**Parameters:**

- **profile_name** (<code>[str](#str)</code>) – Profile whose workflow should be documented.
- **cli_vars** (<code>[Dict](#typing.Dict)</code>) – Configuration overrides used to resolve the workflow.
- **output_path** (<code>[str](#str) | [Path](#pathlib.Path) | None</code>) – Optional destination filename; ``.md`` and ``.html``
select the output format. Without a filename, return Markdown.

**Returns:**

- <code>[Optional](#typing.Optional)[[str](#str)]</code> – Generated document text, or ``None`` on a handled error.

##### `LiteBuild.lite_build_controller.LiteBuildController.get_group_list`

```python
get_group_list()
```

##### `LiteBuild.lite_build_controller.LiteBuildController.get_profile_list`

```python
get_profile_list()
```

##### `LiteBuild.lite_build_controller.LiteBuildController.has_profile`

```python
has_profile(profile_name)
```

Return whether the configured LiteBuild project defines a profile.

##### `LiteBuild.lite_build_controller.LiteBuildController.is_running`

```python
is_running()
```

Return whether a LiteBuild worker thread is currently active.

##### `LiteBuild.lite_build_controller.LiteBuildController.log_received`

```python
log_received = Signal(str)
```

##### `LiteBuild.lite_build_controller.LiteBuildController.parse_vars`

```python
parse_vars(vars_text)
```

Parse space-separated ``KEY=value`` command-line overrides.

##### `LiteBuild.lite_build_controller.LiteBuildController.start_build`

```python
start_build(worker_class, cli_vars, **kwargs)
```

Start a LiteBuild worker and relay its independent output channels.

##### `LiteBuild.lite_build_controller.LiteBuildController.status_update`

```python
status_update = Signal(object)
```

### `LiteBuild.lite_build_runner`

**Classes:**

- [**LiteBuildApp**](#LiteBuild.lite_build_runner.LiteBuildApp) – The GUI application (View) for running LiteBuild.

**Functions:**

- [**main**](#LiteBuild.lite_build_runner.main) – 

#### `LiteBuild.lite_build_runner.LiteBuildApp`

```python
LiteBuildApp(config_name)
```

Bases: <code>[QMainWindow](#PySide6.QtWidgets.QMainWindow)</code>

The GUI application (View) for running LiteBuild.

**Functions:**

- [**closeEvent**](#LiteBuild.lite_build_runner.LiteBuildApp.closeEvent) – 
- [**describe_workflow**](#LiteBuild.lite_build_runner.LiteBuildApp.describe_workflow) – 
- [**on_build_error**](#LiteBuild.lite_build_runner.LiteBuildApp.on_build_error) – 
- [**on_build_finished**](#LiteBuild.lite_build_runner.LiteBuildApp.on_build_finished) – 
- [**on_build_started**](#LiteBuild.lite_build_runner.LiteBuildApp.on_build_started) – 
- [**start_group_build**](#LiteBuild.lite_build_runner.LiteBuildApp.start_group_build) – 
- [**start_profile_build**](#LiteBuild.lite_build_runner.LiteBuildApp.start_profile_build) – 
- [**start_single_step**](#LiteBuild.lite_build_runner.LiteBuildApp.start_single_step) – 
- [**update_console**](#LiteBuild.lite_build_runner.LiteBuildApp.update_console) – 
- [**update_status**](#LiteBuild.lite_build_runner.LiteBuildApp.update_status) – Update the UI from a structured status message.

**Attributes:**

- [**console_output**](#LiteBuild.lite_build_runner.LiteBuildApp.console_output) – 
- [**controller**](#LiteBuild.lite_build_runner.LiteBuildApp.controller) – 
- [**profile_current**](#LiteBuild.lite_build_runner.LiteBuildApp.profile_current) – 
- [**profile_total**](#LiteBuild.lite_build_runner.LiteBuildApp.profile_total) – 
- [**step_current**](#LiteBuild.lite_build_runner.LiteBuildApp.step_current) – 
- [**step_total**](#LiteBuild.lite_build_runner.LiteBuildApp.step_total) – 

##### `LiteBuild.lite_build_runner.LiteBuildApp.closeEvent`

```python
closeEvent(event)
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.console_output`

```python
console_output = QTextEdit()
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.controller`

```python
controller = LiteBuildController(config_name)
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.describe_workflow`

```python
describe_workflow()
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.on_build_error`

```python
on_build_error(error_message)
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.on_build_finished`

```python
on_build_finished()
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.on_build_started`

```python
on_build_started()
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.profile_current`

```python
profile_current = 1
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.profile_total`

```python
profile_total = 1
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.start_group_build`

```python
start_group_build()
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.start_profile_build`

```python
start_profile_build()
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.start_single_step`

```python
start_single_step()
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.step_current`

```python
step_current = 0
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.step_total`

```python
step_total = 6
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.update_console`

```python
update_console(text)
```

##### `LiteBuild.lite_build_runner.LiteBuildApp.update_status`

```python
update_status(message)
```

Update the UI from a structured status message.

**Parameters:**

- **message** (<code>[StatusMessage](#LiteBuild.build_util.StatusMessage)</code>) – Structured build status message.

#### `LiteBuild.lite_build_runner.main`

```python
main()
```

### `LiteBuild.litebuild`

**Classes:**

- [**StopToken**](#LiteBuild.litebuild.StopToken) – Thread-safe cooperative stop state shared across the active build.

**Functions:**

- [**main**](#LiteBuild.litebuild.main) – Run the LiteBuild command-line interface.
- [**parse_cli_vars**](#LiteBuild.litebuild.parse_cli_vars) – Parse command-line KEY=value configuration overrides.

#### `LiteBuild.litebuild.StopToken`

```python
StopToken()
```

Thread-safe cooperative stop state shared across the active build.

**Functions:**

- [**request_stop**](#LiteBuild.litebuild.StopToken.request_stop) – Prevent future step dispatch without interrupting running steps.

**Attributes:**

- [**stop_requested**](#LiteBuild.litebuild.StopToken.stop_requested) (<code>[bool](#bool)</code>) – Return whether the user has requested that no new steps start.

##### `LiteBuild.litebuild.StopToken.request_stop`

```python
request_stop()
```

Prevent future step dispatch without interrupting running steps.

##### `LiteBuild.litebuild.StopToken.stop_requested`

```python
stop_requested: bool
```

Return whether the user has requested that no new steps start.

#### `LiteBuild.litebuild.main`

```python
main()
```

Run the LiteBuild command-line interface.

#### `LiteBuild.litebuild.parse_cli_vars`

```python
parse_cli_vars(var_list)
```

Parse command-line KEY=value configuration overrides.

### `LiteBuild.markdown_writer`

**Classes:**

- [**MarkdownWriter**](#LiteBuild.markdown_writer.MarkdownWriter) – Builds a Markdown document using a simple block/inline writer API.

#### `LiteBuild.markdown_writer.MarkdownWriter`

```python
MarkdownWriter()
```

Builds a Markdown document using a simple block/inline writer API.

**Functions:**

- [**blockquote**](#LiteBuild.markdown_writer.MarkdownWriter.blockquote) – 
- [**bold**](#LiteBuild.markdown_writer.MarkdownWriter.bold) – 
- [**bullet_list**](#LiteBuild.markdown_writer.MarkdownWriter.bullet_list) – 
- [**code**](#LiteBuild.markdown_writer.MarkdownWriter.code) – 
- [**code_block**](#LiteBuild.markdown_writer.MarkdownWriter.code_block) – 
- [**header**](#LiteBuild.markdown_writer.MarkdownWriter.header) – 
- [**horizontal_rule**](#LiteBuild.markdown_writer.MarkdownWriter.horizontal_rule) – 
- [**italic**](#LiteBuild.markdown_writer.MarkdownWriter.italic) – 
- [**line**](#LiteBuild.markdown_writer.MarkdownWriter.line) – 
- [**mermaid_diagram**](#LiteBuild.markdown_writer.MarkdownWriter.mermaid_diagram) – 
- [**paragraph**](#LiteBuild.markdown_writer.MarkdownWriter.paragraph) – 
- [**render**](#LiteBuild.markdown_writer.MarkdownWriter.render) – 

##### `LiteBuild.markdown_writer.MarkdownWriter.blockquote`

```python
blockquote(text)
```

##### `LiteBuild.markdown_writer.MarkdownWriter.bold`

```python
bold(*parts)
```

##### `LiteBuild.markdown_writer.MarkdownWriter.bullet_list`

```python
bullet_list(items)
```

##### `LiteBuild.markdown_writer.MarkdownWriter.code`

```python
code(text)
```

##### `LiteBuild.markdown_writer.MarkdownWriter.code_block`

```python
code_block(code, language='')
```

##### `LiteBuild.markdown_writer.MarkdownWriter.header`

```python
header(level, text)
```

##### `LiteBuild.markdown_writer.MarkdownWriter.horizontal_rule`

```python
horizontal_rule()
```

##### `LiteBuild.markdown_writer.MarkdownWriter.italic`

```python
italic(*parts)
```

##### `LiteBuild.markdown_writer.MarkdownWriter.line`

```python
line(*parts)
```

##### `LiteBuild.markdown_writer.MarkdownWriter.mermaid_diagram`

```python
mermaid_diagram(diagram)
```

##### `LiteBuild.markdown_writer.MarkdownWriter.paragraph`

```python
paragraph(*parts)
```

##### `LiteBuild.markdown_writer.MarkdownWriter.render`

```python
render()
```

### `LiteBuild.namespace_resolver`

Resolve explicitly owned LiteBuild configuration references.

``PROJECT``, ``DIR``, and ``VARS`` are YAML namespaces. ``BUILD`` is a
read-only LiteBuild namespace; step-local ``REQUIRES`` and ``INPUTS`` namespaces are supplied by the
command generator.

**Classes:**

- [**NamespaceResolver**](#LiteBuild.namespace_resolver.NamespaceResolver) – Define reusable directory paths and configuration values.

**Functions:**

- [**resolve_template**](#LiteBuild.namespace_resolver.resolve_template) – Resolve one namespaced template for reporting and provenance callers.

#### `LiteBuild.namespace_resolver.NamespaceResolver`

```python
NamespaceResolver(context, *, allowed_locals=frozenset())
```

Define reusable directory paths and configuration values.

Use DIR and VARS references in workflow templates to share settings
across steps and profiles.

<details class="technical" open markdown="1">
<summary>Technical</summary>

Resolve namespaced values with undefined-name and cycle diagnostics.

</details>

<details class="configuration" open markdown="1">
<summary>Configuration</summary>

DIR: Named directory path templates, referenced as ``{DIR.NAME}``.
    Keys use uppercase letters, digits and underscores, beginning with
    a letter. Profile DIR.INPUT may override the global input path.
VARS: Named configuration values, referenced as ``{VARS.NAME}``.
    Profile values override matching global names. Structured values
    may be stored for applications, but template references must
    resolve to scalars. Undefined references and cycles are errors.

</details>

**Parameters:**

- **context** (<code>[Mapping](#collections.abc.Mapping)[[str](#str), [Any](#typing.Any)]</code>) – Namespaces populated from validated configuration and LiteBuild.

**Functions:**

- [**resolve**](#LiteBuild.namespace_resolver.NamespaceResolver.resolve) – Resolve references recursively, preserving non-string data types.

**Attributes:**

- [**allowed_locals**](#LiteBuild.namespace_resolver.NamespaceResolver.allowed_locals) – 
- [**context**](#LiteBuild.namespace_resolver.NamespaceResolver.context) – 

##### `LiteBuild.namespace_resolver.NamespaceResolver.allowed_locals`

```python
allowed_locals = allowed_locals
```

##### `LiteBuild.namespace_resolver.NamespaceResolver.context`

```python
context = context
```

##### `LiteBuild.namespace_resolver.NamespaceResolver.resolve`

```python
resolve(value, *, location='template')
```

Resolve references recursively, preserving non-string data types.

**Parameters:**

- **value** (<code>[Any](#typing.Any)</code>) – String, list, dictionary, or non-template scalar.
- **location** (<code>[str](#str)</code>) – Configuration location to include in errors.

**Returns:**

- <code>[Any](#typing.Any)</code> – Resolved value with the same outer type as the input.

**Raises:**

- <code>[ValueError](#ValueError)</code> – For unknown references, cycles, or unsupported syntax.

#### `LiteBuild.namespace_resolver.resolve_template`

```python
resolve_template(value, context, *, location='template')
```

Resolve one namespaced template for reporting and provenance callers.

### `LiteBuild.provenance`

Shared provenance analysis for LiteBuild.

This module contains the provenance mechanics shared by reporting and
provenance validation.  It deliberately does not decide whether missing
provenance is a warning or a build failure; that policy belongs to the caller.

Core rules
----------
* A source file is an input to the resolved workflow that is not produced by
  another step in that same resolved workflow.
* Provenance entries classify sources as either INPUT (data) or CONFIG.
  The classification is supplied by the project author; LiteBuild does not
  infer it.
* Exact provenance paths take precedence over wildcard patterns.
* If no exact match exists, exactly one wildcard match is accepted.
* Multiple wildcard matches are ambiguous.
* Multiple exact matches are ambiguous.
* Wildcards use Unix-style glob syntax supported by Python ``fnmatch``.

**Classes:**

- [**ProvenanceAmbiguity**](#LiteBuild.provenance.ProvenanceAmbiguity) – A source path matched more than one equally valid provenance entry.
- [**ProvenanceAnalysis**](#LiteBuild.provenance.ProvenanceAnalysis) – Complete provenance analysis for one resolved workflow.
- [**ProvenanceConfigError**](#LiteBuild.provenance.ProvenanceConfigError) – Raised when the PROVENANCE section itself is invalid.
- [**ProvenanceEntry**](#LiteBuild.provenance.ProvenanceEntry) – Describe the origin of a workflow source file using PROVENANCE.
- [**ProvenanceError**](#LiteBuild.provenance.ProvenanceError) – Base class for provenance errors.
- [**SourceProvenance**](#LiteBuild.provenance.SourceProvenance) – Resolved provenance for one workflow source file.

**Functions:**

- [**analyze_provenance**](#LiteBuild.provenance.analyze_provenance) – Analyze provenance for a resolved LiteBuild workflow.
- [**get_source_files**](#LiteBuild.provenance.get_source_files) – Return workflow inputs that are not outputs of another workflow step.
- [**group_sources_by_entry**](#LiteBuild.provenance.group_sources_by_entry) – Group matched sources by provenance entry for report generation.
- [**is_exact_pattern**](#LiteBuild.provenance.is_exact_pattern) – Return True when *pattern* contains no Unix-style glob metacharacters.
- [**match_provenance**](#LiteBuild.provenance.match_provenance) – Match one source file using LiteBuild provenance precedence rules.
- [**normalize_path**](#LiteBuild.provenance.normalize_path) – Normalize a path for source/output comparison and provenance matching.
- [**resolve_provenance**](#LiteBuild.provenance.resolve_provenance) – Validate and resolve the top-level PROVENANCE section.

#### `LiteBuild.provenance.ProvenanceAmbiguity`

```python
ProvenanceAmbiguity(path, matches)
```

A source path matched more than one equally valid provenance entry.

**Attributes:**

- [**matches**](#LiteBuild.provenance.ProvenanceAmbiguity.matches) (<code>[tuple](#tuple)[[ProvenanceEntry](#LiteBuild.provenance.ProvenanceEntry), ...]</code>) – 
- [**path**](#LiteBuild.provenance.ProvenanceAmbiguity.path) (<code>[str](#str)</code>) – 

##### `LiteBuild.provenance.ProvenanceAmbiguity.matches`

```python
matches: tuple[ProvenanceEntry, ...]
```

##### `LiteBuild.provenance.ProvenanceAmbiguity.path`

```python
path: str
```

#### `LiteBuild.provenance.ProvenanceAnalysis`

```python
ProvenanceAnalysis(sources=list(), missing=list(), ambiguous=list())
```

Complete provenance analysis for one resolved workflow.

**Attributes:**

- [**ambiguous**](#LiteBuild.provenance.ProvenanceAnalysis.ambiguous) (<code>[list](#list)[[ProvenanceAmbiguity](#LiteBuild.provenance.ProvenanceAmbiguity)]</code>) – 
- [**config_sources**](#LiteBuild.provenance.ProvenanceAnalysis.config_sources) (<code>[list](#list)[[SourceProvenance](#LiteBuild.provenance.SourceProvenance)]</code>) – Matched configuration sources.
- [**data_sources**](#LiteBuild.provenance.ProvenanceAnalysis.data_sources) (<code>[list](#list)[[SourceProvenance](#LiteBuild.provenance.SourceProvenance)]</code>) – Matched data sources.
- [**is_complete**](#LiteBuild.provenance.ProvenanceAnalysis.is_complete) (<code>[bool](#bool)</code>) – True when every source has one unambiguous provenance match.
- [**missing**](#LiteBuild.provenance.ProvenanceAnalysis.missing) (<code>[list](#list)[[str](#str)]</code>) – 
- [**sources**](#LiteBuild.provenance.ProvenanceAnalysis.sources) (<code>[list](#list)[[SourceProvenance](#LiteBuild.provenance.SourceProvenance)]</code>) – 

##### `LiteBuild.provenance.ProvenanceAnalysis.ambiguous`

```python
ambiguous: list[ProvenanceAmbiguity] = field(default_factory=list)
```

##### `LiteBuild.provenance.ProvenanceAnalysis.config_sources`

```python
config_sources: list[SourceProvenance]
```

Matched configuration sources.

##### `LiteBuild.provenance.ProvenanceAnalysis.data_sources`

```python
data_sources: list[SourceProvenance]
```

Matched data sources.

##### `LiteBuild.provenance.ProvenanceAnalysis.is_complete`

```python
is_complete: bool
```

True when every source has one unambiguous provenance match.

##### `LiteBuild.provenance.ProvenanceAnalysis.missing`

```python
missing: list[str] = field(default_factory=list)
```

##### `LiteBuild.provenance.ProvenanceAnalysis.sources`

```python
sources: list[SourceProvenance] = field(default_factory=list)
```

#### `LiteBuild.provenance.ProvenanceConfigError`

Bases: <code>[ProvenanceError](#LiteBuild.provenance.ProvenanceError)</code>

Raised when the PROVENANCE section itself is invalid.

#### `LiteBuild.provenance.ProvenanceEntry`

```python
ProvenanceEntry(name, kind, pattern, description, attribution, citation, is_exact)
```

Describe the origin of a workflow source file using PROVENANCE.

Each named declaration identifies either input data or a configuration
asset. Exact path matches take precedence over wildcard matches. Multiple
equally applicable declarations are ambiguous and rejected.

<details class="configuration" open markdown="1">
<summary>Configuration</summary>

INPUT: Path or glob pattern identifying source data. Exactly one of
    INPUT and CONFIG must be supplied. Namespace references resolve
    using the build context.
CONFIG: Path or glob pattern identifying a configuration asset.
    Mutually exclusive with INPUT.
DESCRIPTION: Required nonempty explanation of the source.
ATTRIBUTION: Optional nonempty credit for the source provider.
CITATION: Optional nonempty citation or reference for the source.

</details>

**Attributes:**

- [**attribution**](#LiteBuild.provenance.ProvenanceEntry.attribution) (<code>[str](#str) | None</code>) – 
- [**citation**](#LiteBuild.provenance.ProvenanceEntry.citation) (<code>[str](#str) | None</code>) – 
- [**description**](#LiteBuild.provenance.ProvenanceEntry.description) (<code>[str](#str)</code>) – 
- [**is_exact**](#LiteBuild.provenance.ProvenanceEntry.is_exact) (<code>[bool](#bool)</code>) – 
- [**kind**](#LiteBuild.provenance.ProvenanceEntry.kind) (<code>[str](#str)</code>) – 
- [**name**](#LiteBuild.provenance.ProvenanceEntry.name) (<code>[str](#str)</code>) – 
- [**pattern**](#LiteBuild.provenance.ProvenanceEntry.pattern) (<code>[str](#str)</code>) – 

##### `LiteBuild.provenance.ProvenanceEntry.attribution`

```python
attribution: str | None
```

##### `LiteBuild.provenance.ProvenanceEntry.citation`

```python
citation: str | None
```

##### `LiteBuild.provenance.ProvenanceEntry.description`

```python
description: str
```

##### `LiteBuild.provenance.ProvenanceEntry.is_exact`

```python
is_exact: bool
```

##### `LiteBuild.provenance.ProvenanceEntry.kind`

```python
kind: str
```

##### `LiteBuild.provenance.ProvenanceEntry.name`

```python
name: str
```

##### `LiteBuild.provenance.ProvenanceEntry.pattern`

```python
pattern: str
```

#### `LiteBuild.provenance.ProvenanceError`

Bases: <code>[ValueError](#ValueError)</code>

Base class for provenance errors.

#### `LiteBuild.provenance.SourceProvenance`

```python
SourceProvenance(path, entry)
```

Resolved provenance for one workflow source file.

**Attributes:**

- [**entry**](#LiteBuild.provenance.SourceProvenance.entry) (<code>[ProvenanceEntry](#LiteBuild.provenance.ProvenanceEntry) | None</code>) – 
- [**path**](#LiteBuild.provenance.SourceProvenance.path) (<code>[str](#str)</code>) – 

##### `LiteBuild.provenance.SourceProvenance.entry`

```python
entry: ProvenanceEntry | None
```

##### `LiteBuild.provenance.SourceProvenance.path`

```python
path: str
```

#### `LiteBuild.provenance.analyze_provenance`

```python
analyze_provenance(command_map, provenance_config, variables=None, *, resolver=None)
```

Analyze provenance for a resolved LiteBuild workflow.

This is the primary shared entry point for both BuildReporter and
provenance validation.

#### `LiteBuild.provenance.get_source_files`

```python
get_source_files(command_map)
```

Return workflow inputs that are not outputs of another workflow step.

``command_map`` is expected to contain planner-resolved entries with
``output`` and ``input_files`` fields.

Results are normalized, de-duplicated, and sorted by pathname.

#### `LiteBuild.provenance.group_sources_by_entry`

```python
group_sources_by_entry(sources)
```

Group matched sources by provenance entry for report generation.

Groups are ordered by provenance logical name.  Paths within each group are
sorted by pathname.

#### `LiteBuild.provenance.is_exact_pattern`

```python
is_exact_pattern(pattern)
```

Return True when *pattern* contains no Unix-style glob metacharacters.

#### `LiteBuild.provenance.match_provenance`

```python
match_provenance(source_file, entries)
```

Match one source file using LiteBuild provenance precedence rules.

**Returns:**

- **ProvenanceEntry** (<code>[ProvenanceEntry](#LiteBuild.provenance.ProvenanceEntry) | None | [ProvenanceAmbiguity](#LiteBuild.provenance.ProvenanceAmbiguity)</code>) – 
One unambiguous match.
- **None** (<code>[ProvenanceEntry](#LiteBuild.provenance.ProvenanceEntry) | None | [ProvenanceAmbiguity](#LiteBuild.provenance.ProvenanceAmbiguity)</code>) – 
No provenance declaration matched.
- **ProvenanceAmbiguity** (<code>[ProvenanceEntry](#LiteBuild.provenance.ProvenanceEntry) | None | [ProvenanceAmbiguity](#LiteBuild.provenance.ProvenanceAmbiguity)</code>) – 
Multiple exact matches, or multiple wildcard matches when no exact
match exists.

#### `LiteBuild.provenance.normalize_path`

```python
normalize_path(path)
```

Normalize a path for source/output comparison and provenance matching.

The result remains relative if the input is relative.  This intentionally
does not call ``Path.resolve()`` because provenance patterns can describe
files that do not yet exist and because resolution would make matching
depend on the current working directory.

#### `LiteBuild.provenance.resolve_provenance`

```python
resolve_provenance(provenance_config, variables=None, *, resolver=None)
```

Validate and resolve the top-level PROVENANCE section.

The input has already passed LiteBuild schema validation. This function
resolves provenance paths and carries reporting metadata forward.

``resolver`` allows LiteBuild to reuse its normal variable-resolution
implementation.  When omitted, Python ``str.format_map`` is used.

### `LiteBuild.schema`

**Classes:**

- [**LiteBuildValidator**](#LiteBuild.schema.LiteBuildValidator) – A custom Cerberus Validator that enforces LiteBuild's naming conventions
- [**YAMLSection**](#LiteBuild.schema.YAMLSection) – Define the top-level sections of a LiteBuild configuration.

**Attributes:**

- [**BUILD_SCHEMA**](#LiteBuild.schema.BUILD_SCHEMA) – 
- [**docs_group_schema**](#LiteBuild.schema.docs_group_schema) – 
- [**parameter_set_schema**](#LiteBuild.schema.parameter_set_schema) – 
- [**provenance_entry_schema**](#LiteBuild.schema.provenance_entry_schema) – 
- [**templated_rule_schema**](#LiteBuild.schema.templated_rule_schema) – 
- [**variable_value_schema**](#LiteBuild.schema.variable_value_schema) – 
- [**workflow_step_schema**](#LiteBuild.schema.workflow_step_schema) – 

#### `LiteBuild.schema.BUILD_SCHEMA`

```python
BUILD_SCHEMA = {'config_type': {'type': 'string', 'required': True, 'allowed': ['LiteBuild']}, 'PROJECT': {'type': 'dict', 'schema': {'NAME': {'type': 'string', 'required': True, 'empty': False}, 'DESCRIPTION': {'type': 'string', 'required': True}, 'TARGET_STEP': {'type': 'string', 'required': True}, 'PROVENANCE_CHECK': {'type': 'string', 'allowed': ['off', 'warn', 'fail'], 'default': 'off'}, 'GENERATE_WORKFLOW_MARKDOWN': {'type': 'boolean', 'default': False}, 'GENERATE_PROVENANCE_JSON': {'type': 'boolean', 'default': False}}, 'default': {}}, 'DOCS': {'type': 'dict', 'required': False, 'schema': {'RENDER_DOC': {'type': 'string', 'required': False, 'empty': False}, 'GROUPS': {'type': 'dict', 'keysrules': {'type': 'string', 'regex': '^[A-Z][A-Za-z0-9]*$'}, 'valuesrules': docs_group_schema}}, 'allow_unknown': False}, 'DIR': {'type': 'dict', 'keysrules': {'type': 'string', 'regex': '^[A-Z][A-Z0-9_]*$'}, 'valuesrules': {'type': 'string'}, 'default': {}}, 'VARS': {'type': 'dict', 'keysrules': {'type': 'string', 'regex': '^[A-Z][A-Z0-9_]*$'}, 'valuesrules': variable_value_schema, 'default': {}}, 'PARAMETERS': {'type': 'dict', 'valuesrules': parameter_set_schema, 'check_with': 'parameter_step_ids', 'default': {}}, 'PROVENANCE': {'type': 'dict', 'valuesrules': provenance_entry_schema, 'default': {}}, 'PROFILES': {'type': 'dict', 'keysrules': {'type': 'string', 'check_with': 'profile_name'}, 'valuesrules': {'type': 'dict', 'schema': {'DIR': {'type': 'dict', 'schema': {'INPUT': {'type': 'string'}}}, 'INPUT_FILES': {'type': 'list', 'schema': {'type': 'string'}, 'required': False}, 'VARS': {'type': 'dict', 'keysrules': {'type': 'string', 'regex': '^[A-Z][A-Z0-9_]*$'}, 'valuesrules': variable_value_schema, 'default': {}}, 'PARAMETERS': {'type': 'dict', 'valuesrules': parameter_set_schema, 'check_with': 'parameter_step_ids', 'default': {}}}}, 'default': {}}, 'PROFILE_GROUPS': {'type': 'dict', 'required': False, 'valuesrules': {'type': 'list', 'schema': {'type': 'string', 'empty': False}, 'meta': {'references': 'PROFILES'}}, 'default': {}}, 'WORKFLOW': {'type': 'dict', 'required': True, 'keysrules': {'type': 'string', 'check_with': 'pascalcase'}, 'valuesrules': {'type': 'dict', 'schema': workflow_step_schema}}}
```

#### `LiteBuild.schema.LiteBuildValidator`

Bases: <code>[Validator](#cerberus.Validator)</code>

A custom Cerberus Validator that enforces LiteBuild's naming conventions
and the use of WORKFLOW step IDs as the canonical step identity.

#### `LiteBuild.schema.YAMLSection`

Bases: <code>[StrEnum](#enum.StrEnum)</code>

Define the top-level sections of a LiteBuild configuration.

PROJECT identifies the build and its default target; DIR and VARS supply
named template values. WORKFLOW defines the dependency graph, PARAMETERS
supplies command options, and PROFILES specializes the build for each area.
PROFILE_GROUPS selects batches of profiles. PROVENANCE and DOCS describe
source ownership and workflow presentation.

<details class="configuration" open markdown="1">
<summary>Configuration</summary>

NAME: Required project name, used to identify the build.
DESCRIPTION: Required project description for workflow reports.
TARGET_STEP: Default final WORKFLOW step ID. The selected target and
    its transitive prerequisites determine the execution subgraph.
PROVENANCE_CHECK: Missing source provenance policy: off (default),
    warn, or fail. Ambiguous matches are invalid regardless of policy.
GENERATE_WORKFLOW_MARKDOWN: Optional boolean, default false. Accepted
    by the schema but not consumed by the current LiteBuild engine.
GENERATE_PROVENANCE_JSON: Optional boolean, default false. Accepted
    by the schema but not consumed by the current LiteBuild engine.

</details>

**Attributes:**

- [**DIR**](#LiteBuild.schema.YAMLSection.DIR) – 
- [**DOCS**](#LiteBuild.schema.YAMLSection.DOCS) – 
- [**PARAMETERS**](#LiteBuild.schema.YAMLSection.PARAMETERS) – 
- [**PROFILES**](#LiteBuild.schema.YAMLSection.PROFILES) – 
- [**PROFILE_GROUPS**](#LiteBuild.schema.YAMLSection.PROFILE_GROUPS) – 
- [**PROJECT**](#LiteBuild.schema.YAMLSection.PROJECT) – 
- [**PROVENANCE**](#LiteBuild.schema.YAMLSection.PROVENANCE) – 
- [**VARS**](#LiteBuild.schema.YAMLSection.VARS) – 
- [**WORKFLOW**](#LiteBuild.schema.YAMLSection.WORKFLOW) – 

##### `LiteBuild.schema.YAMLSection.DIR`

```python
DIR = 'DIR'
```

##### `LiteBuild.schema.YAMLSection.DOCS`

```python
DOCS = 'DOCS'
```

##### `LiteBuild.schema.YAMLSection.PARAMETERS`

```python
PARAMETERS = 'PARAMETERS'
```

##### `LiteBuild.schema.YAMLSection.PROFILES`

```python
PROFILES = 'PROFILES'
```

##### `LiteBuild.schema.YAMLSection.PROFILE_GROUPS`

```python
PROFILE_GROUPS = 'PROFILE_GROUPS'
```

##### `LiteBuild.schema.YAMLSection.PROJECT`

```python
PROJECT = 'PROJECT'
```

##### `LiteBuild.schema.YAMLSection.PROVENANCE`

```python
PROVENANCE = 'PROVENANCE'
```

##### `LiteBuild.schema.YAMLSection.VARS`

```python
VARS = 'VARS'
```

##### `LiteBuild.schema.YAMLSection.WORKFLOW`

```python
WORKFLOW = 'WORKFLOW'
```

#### `LiteBuild.schema.docs_group_schema`

```python
docs_group_schema = {'type': 'dict', 'schema': {'DESCRIPTION': {'type': 'string', 'required': False, 'empty': False}}, 'allow_unknown': False}
```

#### `LiteBuild.schema.parameter_set_schema`

```python
parameter_set_schema = {'type': 'dict', 'valuesrules': {'type': ['string', 'number', 'boolean', 'list'], 'schema': {'type': 'string'}, 'nullable': True}}
```

#### `LiteBuild.schema.provenance_entry_schema`

```python
provenance_entry_schema = {'type': 'dict', 'schema': {'INPUT': {'type': 'string', 'empty': False, 'excludes': 'CONFIG'}, 'CONFIG': {'type': 'string', 'empty': False, 'excludes': 'INPUT'}, 'DESCRIPTION': {'type': 'string', 'required': True, 'empty': False}, 'ATTRIBUTION': {'type': 'string', 'required': False, 'empty': False}, 'CITATION': {'type': 'string', 'required': False, 'empty': False}}, 'allow_unknown': False, 'check_with': 'provenance_source'}
```

#### `LiteBuild.schema.templated_rule_schema`

```python
templated_rule_schema = {'DASH': {'type': 'string', 'default': '-'}, 'COMMAND': {'type': 'string', 'required': True}, 'UNQUOTED_PARAMS': {'type': 'list', 'schema': {'type': 'string'}, 'default': []}, 'INPUT_STYLE': {'type': 'string', 'allowed': ['positional', 'switch'], 'default': 'positional'}, 'INPUT_SWITCH_NAME': {'type': 'string'}, 'INPUT_QUOTED': {'type': 'boolean', 'default': True}, 'NO_INPUTS': {'type': 'boolean', 'default': False}}
```

#### `LiteBuild.schema.variable_value_schema`

```python
variable_value_schema = {'nullable': True, 'anyof': [{'type': ['string', 'number', 'boolean']}, {'type': 'list', 'schema': {'type': 'string'}}, {'type': 'dict'}]}
```

#### `LiteBuild.schema.workflow_step_schema`

```python
workflow_step_schema = {'RULE': {'type': 'dict', 'required': True, 'schema': templated_rule_schema, 'allow_unknown': False}, 'DESCRIPTION': {'type': 'string', 'required': False}, 'OUTPUT': {'type': 'string', 'required': True}, 'ENABLED': {'type': 'boolean', 'default': True}, 'REQUIRES': {'type': 'dict', 'keysrules': {'type': 'string', 'regex': '^[a-z][a-z0-9_]*$'}, 'valuesrules': {'type': 'string', 'check_with': 'pascalcase'}, 'default': {}, 'meta': {'references': 'WORKFLOW'}}, 'INPUTS': {'type': 'dict', 'keysrules': {'type': 'string', 'regex': '^[a-z][a-z0-9_]*$'}, 'valuesrules': {'type': 'string', 'empty': False}, 'default': {}}, 'PARAMETERS': {**parameter_set_schema, 'default': {}}}
```

### `LiteBuild.severity_formatter`

Shared line-oriented severity formatting for CLI tools and LiteBuild.

The first line carries a full prefix; continuation lines carry the severity
symbol so line-oriented log consumers can still classify each line.

**Classes:**

- [**SeverityFormatter**](#LiteBuild.severity_formatter.SeverityFormatter) – Apply shared severity conventions to Python logging records.

**Functions:**

- [**configure_logging**](#LiteBuild.severity_formatter.configure_logging) – Configure CLI root logging. Call at entry point, not in libraries.
- [**format_severity_lines**](#LiteBuild.severity_formatter.format_severity_lines) – Prefix nonempty lines while preserving whitespace and blank lines.

**Attributes:**

- [**PREFIXES**](#LiteBuild.severity_formatter.PREFIXES) – 

#### `LiteBuild.severity_formatter.PREFIXES`

```python
PREFIXES = {logging.DEBUG: ('DEBUG', 'DEBUG'), logging.INFO: ('', ''), logging.WARNING: ('⚠️ WARNING', '⚠️'), logging.ERROR: ('❌ ERROR', '❌'), logging.CRITICAL: ('❌ CRITICAL', '❌')}
```

#### `LiteBuild.severity_formatter.SeverityFormatter`

Bases: <code>[Formatter](#logging.Formatter)</code>

Apply shared severity conventions to Python logging records.

**Functions:**

- [**format**](#LiteBuild.severity_formatter.SeverityFormatter.format) – 

##### `LiteBuild.severity_formatter.SeverityFormatter.format`

```python
format(record)
```

#### `LiteBuild.severity_formatter.configure_logging`

```python
configure_logging(*, verbose=False, stream=None)
```

Configure CLI root logging. Call at entry point, not in libraries.

#### `LiteBuild.severity_formatter.format_severity_lines`

```python
format_severity_lines(message, level)
```

Prefix nonempty lines while preserving whitespace and blank lines.

Only the first nonempty line gets the full severity label. Continuation
lines receive the symbol, making each line independently classifiable.

### `LiteBuild.sleep_inhibitor`

**Classes:**

- [**SleepInhibitor**](#LiteBuild.sleep_inhibitor.SleepInhibitor) – Prevents the OS from going to sleep during long tasks.

#### `LiteBuild.sleep_inhibitor.SleepInhibitor`

```python
SleepInhibitor()
```

Prevents the OS from going to sleep during long tasks.
Supports macOS (caffeinate) and Linux (systemd-inhibit).

**Functions:**

- [**start**](#LiteBuild.sleep_inhibitor.SleepInhibitor.start) – Starts the keep-awake process.
- [**stop**](#LiteBuild.sleep_inhibitor.SleepInhibitor.stop) – Stops the keep-awake process.

##### `LiteBuild.sleep_inhibitor.SleepInhibitor.start`

```python
start()
```

Starts the keep-awake process.

##### `LiteBuild.sleep_inhibitor.SleepInhibitor.stop`

```python
stop()
```

Stops the keep-awake process.

### `LiteBuild.status_emitter`

**Classes:**

- [**StatusEmitter**](#LiteBuild.status_emitter.StatusEmitter) – Emit LiteBuild structured status as newline-delimited JSON.

**Functions:**

- [**emit_status**](#LiteBuild.status_emitter.emit_status) – Emit a status message when structured status output is enabled.

#### `LiteBuild.status_emitter.StatusEmitter`

```python
StatusEmitter(output=sys.stderr)
```

Emit LiteBuild structured status as newline-delimited JSON.

This transport is intentionally separate from BuildLogger. CLI callers use
stderr;.

**Functions:**

- [**emit**](#LiteBuild.status_emitter.StatusEmitter.emit) – Write one complete NDJSON status record and flush immediately.

**Attributes:**

- [**output**](#LiteBuild.status_emitter.StatusEmitter.output) – 

##### `LiteBuild.status_emitter.StatusEmitter.emit`

```python
emit(message)
```

Write one complete NDJSON status record and flush immediately.

##### `LiteBuild.status_emitter.StatusEmitter.output`

```python
output = output
```

#### `LiteBuild.status_emitter.emit_status`

```python
emit_status(status_emitter, message)
```

Emit a status message when structured status output is enabled.

### `LiteBuild.status_message`

**Classes:**

- [**BuildFinish**](#LiteBuild.status_message.BuildFinish) – 
- [**BuildStart**](#LiteBuild.status_message.BuildStart) – 
- [**BuildStopped**](#LiteBuild.status_message.BuildStopped) – 
- [**BuildStopping**](#LiteBuild.status_message.BuildStopping) – 
- [**GroupFinish**](#LiteBuild.status_message.GroupFinish) – 
- [**GroupStart**](#LiteBuild.status_message.GroupStart) – 
- [**ProfileFinish**](#LiteBuild.status_message.ProfileFinish) – 
- [**ProfileStart**](#LiteBuild.status_message.ProfileStart) – 
- [**StepFinish**](#LiteBuild.status_message.StepFinish) – 
- [**StepOutputProgress**](#LiteBuild.status_message.StepOutputProgress) – Uninterpreted carriage-return tool output (not a log record).
- [**StepProgress**](#LiteBuild.status_message.StepProgress) – 
- [**StepStart**](#LiteBuild.status_message.StepStart) – 
- [**StepsSkipped**](#LiteBuild.status_message.StepsSkipped) – 

**Functions:**

- [**from_dict**](#LiteBuild.status_message.from_dict) – Decode a status-message mapping into its concrete dataclass.
- [**from_json**](#LiteBuild.status_message.from_json) – Decode one JSON status record.
- [**to_dict**](#LiteBuild.status_message.to_dict) – Serialize a status message to a JSON-compatible dictionary.
- [**to_json**](#LiteBuild.status_message.to_json) – Serialize one status message as a compact NDJSON record body.

**Attributes:**

- [**StatusMessage**](#LiteBuild.status_message.StatusMessage) (<code>[TypeAlias](#typing.TypeAlias)</code>) – 

#### `LiteBuild.status_message.BuildFinish`

```python
BuildFinish(success, elapsed_s, status_text)
```

**Attributes:**

- [**elapsed_s**](#LiteBuild.status_message.BuildFinish.elapsed_s) (<code>[float](#float)</code>) – 
- [**event**](#LiteBuild.status_message.BuildFinish.event) (<code>[str](#str)</code>) – 
- [**status_text**](#LiteBuild.status_message.BuildFinish.status_text) (<code>[str](#str)</code>) – 
- [**success**](#LiteBuild.status_message.BuildFinish.success) (<code>[bool](#bool)</code>) – 

##### `LiteBuild.status_message.BuildFinish.elapsed_s`

```python
elapsed_s: float
```

##### `LiteBuild.status_message.BuildFinish.event`

```python
event: str = field(default='build_finish', init=False)
```

##### `LiteBuild.status_message.BuildFinish.status_text`

```python
status_text: str
```

##### `LiteBuild.status_message.BuildFinish.success`

```python
success: bool
```

#### `LiteBuild.status_message.BuildStart`

```python
BuildStart(target)
```

**Attributes:**

- [**event**](#LiteBuild.status_message.BuildStart.event) (<code>[str](#str)</code>) – 
- [**target**](#LiteBuild.status_message.BuildStart.target) (<code>[str](#str)</code>) – 

##### `LiteBuild.status_message.BuildStart.event`

```python
event: str = field(default='build_start', init=False)
```

##### `LiteBuild.status_message.BuildStart.target`

```python
target: str
```

#### `LiteBuild.status_message.BuildStopped`

```python
BuildStopped(elapsed_s, status_text)
```

**Attributes:**

- [**elapsed_s**](#LiteBuild.status_message.BuildStopped.elapsed_s) (<code>[float](#float)</code>) – 
- [**event**](#LiteBuild.status_message.BuildStopped.event) (<code>[str](#str)</code>) – 
- [**status_text**](#LiteBuild.status_message.BuildStopped.status_text) (<code>[str](#str)</code>) – 

##### `LiteBuild.status_message.BuildStopped.elapsed_s`

```python
elapsed_s: float
```

##### `LiteBuild.status_message.BuildStopped.event`

```python
event: str = field(default='build_stopped', init=False)
```

##### `LiteBuild.status_message.BuildStopped.status_text`

```python
status_text: str
```

#### `LiteBuild.status_message.BuildStopping`

```python
BuildStopping(status_text)
```

**Attributes:**

- [**event**](#LiteBuild.status_message.BuildStopping.event) (<code>[str](#str)</code>) – 
- [**status_text**](#LiteBuild.status_message.BuildStopping.status_text) (<code>[str](#str)</code>) – 

##### `LiteBuild.status_message.BuildStopping.event`

```python
event: str = field(default='build_stopping', init=False)
```

##### `LiteBuild.status_message.BuildStopping.status_text`

```python
status_text: str
```

#### `LiteBuild.status_message.GroupFinish`

```python
GroupFinish(name, success, elapsed_s, status_text)
```

**Attributes:**

- [**elapsed_s**](#LiteBuild.status_message.GroupFinish.elapsed_s) (<code>[float](#float)</code>) – 
- [**event**](#LiteBuild.status_message.GroupFinish.event) (<code>[str](#str)</code>) – 
- [**name**](#LiteBuild.status_message.GroupFinish.name) (<code>[str](#str)</code>) – 
- [**status_text**](#LiteBuild.status_message.GroupFinish.status_text) (<code>[str](#str)</code>) – 
- [**success**](#LiteBuild.status_message.GroupFinish.success) (<code>[bool](#bool)</code>) – 

##### `LiteBuild.status_message.GroupFinish.elapsed_s`

```python
elapsed_s: float
```

##### `LiteBuild.status_message.GroupFinish.event`

```python
event: str = field(default='group_finish', init=False)
```

##### `LiteBuild.status_message.GroupFinish.name`

```python
name: str
```

##### `LiteBuild.status_message.GroupFinish.status_text`

```python
status_text: str
```

##### `LiteBuild.status_message.GroupFinish.success`

```python
success: bool
```

#### `LiteBuild.status_message.GroupStart`

```python
GroupStart(name, index, total, profiles)
```

**Attributes:**

- [**event**](#LiteBuild.status_message.GroupStart.event) (<code>[str](#str)</code>) – 
- [**index**](#LiteBuild.status_message.GroupStart.index) (<code>[int](#int)</code>) – 
- [**name**](#LiteBuild.status_message.GroupStart.name) (<code>[str](#str)</code>) – 
- [**profiles**](#LiteBuild.status_message.GroupStart.profiles) (<code>[tuple](#tuple)[[str](#str), ...]</code>) – 
- [**total**](#LiteBuild.status_message.GroupStart.total) (<code>[int](#int)</code>) – 

##### `LiteBuild.status_message.GroupStart.event`

```python
event: str = field(default='group_start', init=False)
```

##### `LiteBuild.status_message.GroupStart.index`

```python
index: int
```

##### `LiteBuild.status_message.GroupStart.name`

```python
name: str
```

##### `LiteBuild.status_message.GroupStart.profiles`

```python
profiles: tuple[str, ...]
```

##### `LiteBuild.status_message.GroupStart.total`

```python
total: int
```

#### `LiteBuild.status_message.ProfileFinish`

```python
ProfileFinish(name, success, elapsed_s, status_text)
```

**Attributes:**

- [**elapsed_s**](#LiteBuild.status_message.ProfileFinish.elapsed_s) (<code>[float](#float)</code>) – 
- [**event**](#LiteBuild.status_message.ProfileFinish.event) (<code>[str](#str)</code>) – 
- [**name**](#LiteBuild.status_message.ProfileFinish.name) (<code>[str](#str)</code>) – 
- [**status_text**](#LiteBuild.status_message.ProfileFinish.status_text) (<code>[str](#str)</code>) – 
- [**success**](#LiteBuild.status_message.ProfileFinish.success) (<code>[bool](#bool)</code>) – 

##### `LiteBuild.status_message.ProfileFinish.elapsed_s`

```python
elapsed_s: float
```

##### `LiteBuild.status_message.ProfileFinish.event`

```python
event: str = field(default='profile_finish', init=False)
```

##### `LiteBuild.status_message.ProfileFinish.name`

```python
name: str
```

##### `LiteBuild.status_message.ProfileFinish.status_text`

```python
status_text: str
```

##### `LiteBuild.status_message.ProfileFinish.success`

```python
success: bool
```

#### `LiteBuild.status_message.ProfileStart`

```python
ProfileStart(name, index, total, step_total, step_run_total, steps_to_run, progress_mode='steps', estimated_total_s=None)
```

**Attributes:**

- [**estimated_total_s**](#LiteBuild.status_message.ProfileStart.estimated_total_s) (<code>[float](#float) | None</code>) – 
- [**event**](#LiteBuild.status_message.ProfileStart.event) (<code>[str](#str)</code>) – 
- [**index**](#LiteBuild.status_message.ProfileStart.index) (<code>[int](#int)</code>) – 
- [**name**](#LiteBuild.status_message.ProfileStart.name) (<code>[str](#str)</code>) – 
- [**progress_mode**](#LiteBuild.status_message.ProfileStart.progress_mode) (<code>[str](#str)</code>) – 
- [**step_run_total**](#LiteBuild.status_message.ProfileStart.step_run_total) (<code>[int](#int)</code>) – 
- [**step_total**](#LiteBuild.status_message.ProfileStart.step_total) (<code>[int](#int)</code>) – 
- [**steps_to_run**](#LiteBuild.status_message.ProfileStart.steps_to_run) (<code>[tuple](#tuple)[[str](#str), ...]</code>) – 
- [**total**](#LiteBuild.status_message.ProfileStart.total) (<code>[int](#int)</code>) – 

##### `LiteBuild.status_message.ProfileStart.estimated_total_s`

```python
estimated_total_s: float | None = None
```

##### `LiteBuild.status_message.ProfileStart.event`

```python
event: str = field(default='profile_start', init=False)
```

##### `LiteBuild.status_message.ProfileStart.index`

```python
index: int
```

##### `LiteBuild.status_message.ProfileStart.name`

```python
name: str
```

##### `LiteBuild.status_message.ProfileStart.progress_mode`

```python
progress_mode: str = 'steps'
```

##### `LiteBuild.status_message.ProfileStart.step_run_total`

```python
step_run_total: int
```

##### `LiteBuild.status_message.ProfileStart.step_total`

```python
step_total: int
```

##### `LiteBuild.status_message.ProfileStart.steps_to_run`

```python
steps_to_run: tuple[str, ...]
```

##### `LiteBuild.status_message.ProfileStart.total`

```python
total: int
```

#### `LiteBuild.status_message.StatusMessage`

```python
StatusMessage: TypeAlias = BuildStart | BuildStopping | BuildStopped | GroupStart | ProfileStart | StepsSkipped | StepStart | StepProgress | StepOutputProgress | StepFinish | ProfileFinish | GroupFinish | BuildFinish
```

#### `LiteBuild.status_message.StepFinish`

```python
StepFinish(name, success, elapsed_s, status_text)
```

**Attributes:**

- [**elapsed_s**](#LiteBuild.status_message.StepFinish.elapsed_s) (<code>[float](#float)</code>) – 
- [**event**](#LiteBuild.status_message.StepFinish.event) (<code>[str](#str)</code>) – 
- [**name**](#LiteBuild.status_message.StepFinish.name) (<code>[str](#str)</code>) – 
- [**status_text**](#LiteBuild.status_message.StepFinish.status_text) (<code>[str](#str)</code>) – 
- [**success**](#LiteBuild.status_message.StepFinish.success) (<code>[bool](#bool)</code>) – 

##### `LiteBuild.status_message.StepFinish.elapsed_s`

```python
elapsed_s: float
```

##### `LiteBuild.status_message.StepFinish.event`

```python
event: str = field(default='step_finish', init=False)
```

##### `LiteBuild.status_message.StepFinish.name`

```python
name: str
```

##### `LiteBuild.status_message.StepFinish.status_text`

```python
status_text: str
```

##### `LiteBuild.status_message.StepFinish.success`

```python
success: bool
```

#### `LiteBuild.status_message.StepOutputProgress`

```python
StepOutputProgress(name, text)
```

Uninterpreted carriage-return tool output (not a log record).

**Attributes:**

- [**event**](#LiteBuild.status_message.StepOutputProgress.event) (<code>[str](#str)</code>) – 
- [**name**](#LiteBuild.status_message.StepOutputProgress.name) (<code>[str](#str)</code>) – 
- [**text**](#LiteBuild.status_message.StepOutputProgress.text) (<code>[str](#str)</code>) – 

##### `LiteBuild.status_message.StepOutputProgress.event`

```python
event: str = field(default='step_output_progress', init=False)
```

##### `LiteBuild.status_message.StepOutputProgress.name`

```python
name: str
```

##### `LiteBuild.status_message.StepOutputProgress.text`

```python
text: str
```

#### `LiteBuild.status_message.StepProgress`

```python
StepProgress(name, progress)
```

**Attributes:**

- [**event**](#LiteBuild.status_message.StepProgress.event) (<code>[str](#str)</code>) – 
- [**name**](#LiteBuild.status_message.StepProgress.name) (<code>[str](#str)</code>) – 
- [**progress**](#LiteBuild.status_message.StepProgress.progress) (<code>[float](#float)</code>) – 

##### `LiteBuild.status_message.StepProgress.event`

```python
event: str = field(default='step_progress', init=False)
```

##### `LiteBuild.status_message.StepProgress.name`

```python
name: str
```

##### `LiteBuild.status_message.StepProgress.progress`

```python
progress: float
```

#### `LiteBuild.status_message.StepStart`

```python
StepStart(name, index, total, status_text)
```

**Attributes:**

- [**event**](#LiteBuild.status_message.StepStart.event) (<code>[str](#str)</code>) – 
- [**index**](#LiteBuild.status_message.StepStart.index) (<code>[int](#int)</code>) – 
- [**name**](#LiteBuild.status_message.StepStart.name) (<code>[str](#str)</code>) – 
- [**status_text**](#LiteBuild.status_message.StepStart.status_text) (<code>[str](#str)</code>) – 
- [**total**](#LiteBuild.status_message.StepStart.total) (<code>[int](#int)</code>) – 

##### `LiteBuild.status_message.StepStart.event`

```python
event: str = field(default='step_start', init=False)
```

##### `LiteBuild.status_message.StepStart.index`

```python
index: int
```

##### `LiteBuild.status_message.StepStart.name`

```python
name: str
```

##### `LiteBuild.status_message.StepStart.status_text`

```python
status_text: str
```

##### `LiteBuild.status_message.StepStart.total`

```python
total: int
```

#### `LiteBuild.status_message.StepsSkipped`

```python
StepsSkipped(names)
```

**Attributes:**

- [**event**](#LiteBuild.status_message.StepsSkipped.event) (<code>[str](#str)</code>) – 
- [**names**](#LiteBuild.status_message.StepsSkipped.names) (<code>[tuple](#tuple)[[str](#str), ...]</code>) – 

##### `LiteBuild.status_message.StepsSkipped.event`

```python
event: str = field(default='steps_skipped', init=False)
```

##### `LiteBuild.status_message.StepsSkipped.names`

```python
names: tuple[str, ...]
```

#### `LiteBuild.status_message.from_dict`

```python
from_dict(payload)
```

Decode a status-message mapping into its concrete dataclass.

The ``event`` field selects the message type. Every constructor field for
that message is required; missing fields fail rather than receiving runtime
defaults.

#### `LiteBuild.status_message.from_json`

```python
from_json(text)
```

Decode one JSON status record.

#### `LiteBuild.status_message.to_dict`

```python
to_dict(message)
```

Serialize a status message to a JSON-compatible dictionary.

#### `LiteBuild.status_message.to_json`

```python
to_json(message)
```

Serialize one status message as a compact NDJSON record body.

### `LiteBuild.tools`

**Modules:**

- [**rename_build_steps**](#LiteBuild.tools.rename_build_steps) – Safely rename LiteBuild workflow steps and profile-scoped state keys.

#### `LiteBuild.tools.rename_build_steps`

Safely rename LiteBuild workflow steps and profile-scoped state keys.

The utility uses LiteBuild's authoritative Cerberus configuration loader and
state-file naming/validation. It never executes a build or recalculates hashes.

**Classes:**

- [**MigrationError**](#LiteBuild.tools.rename_build_steps.MigrationError) – An unsafe or invalid migration that must not be committed.

**Functions:**

- [**main**](#LiteBuild.tools.rename_build_steps.main) – Run the safe migration CLI, returning nonzero on any failure.
- [**migrate**](#LiteBuild.tools.rename_build_steps.migrate) – Validate, back up, migrate, and verify a LiteBuild build and its states.
- [**migrate_render_only**](#LiteBuild.tools.rename_build_steps.migrate_render_only) – Rename render-manifest identifiers without modifying build or state files.

**Attributes:**

- [**NEW_PATTERN**](#LiteBuild.tools.rename_build_steps.NEW_PATTERN) – 
- [**OLD_PATTERN**](#LiteBuild.tools.rename_build_steps.OLD_PATTERN) – 
- [**OPAQUE_FIELDS**](#LiteBuild.tools.rename_build_steps.OPAQUE_FIELDS) – 
- [**PROFILE_SECTION**](#LiteBuild.tools.rename_build_steps.PROFILE_SECTION) – 
- [**STEP_SECTION**](#LiteBuild.tools.rename_build_steps.STEP_SECTION) – 

##### `LiteBuild.tools.rename_build_steps.MigrationError`

Bases: <code>[Exception](#Exception)</code>

An unsafe or invalid migration that must not be committed.

##### `LiteBuild.tools.rename_build_steps.NEW_PATTERN`

```python
NEW_PATTERN = re.compile('^[A-Z][A-Za-z0-9]*(?:-[A-Z][A-Za-z0-9]*)?$')
```

##### `LiteBuild.tools.rename_build_steps.OLD_PATTERN`

```python
OLD_PATTERN = re.compile('^[A-Z][A-Za-z0-9]*$')
```

##### `LiteBuild.tools.rename_build_steps.OPAQUE_FIELDS`

```python
OPAQUE_FIELDS = frozenset({'COMMAND', 'DESCRIPTION', 'OUTPUT', 'INPUTS', 'RULE', 'DASH', 'UNQUOTED_PARAMS', 'NO_INPUTS'})
```

##### `LiteBuild.tools.rename_build_steps.PROFILE_SECTION`

```python
PROFILE_SECTION = 'PROFILES'
```

##### `LiteBuild.tools.rename_build_steps.STEP_SECTION`

```python
STEP_SECTION = 'WORKFLOW'
```

##### `LiteBuild.tools.rename_build_steps.main`

```python
main(argv=None)
```

Run the safe migration CLI, returning nonzero on any failure.

##### `LiteBuild.tools.rename_build_steps.migrate`

```python
migrate(build_path, mapping_path, *, dry_run=False, render_config=None)
```

Validate, back up, migrate, and verify a LiteBuild build and its states.

**Parameters:**

- **build_path** (<code>[Path](#pathlib.Path)</code>) – LiteBuild YAML configuration path.
- **mapping_path** (<code>[Path](#pathlib.Path)</code>) – YAML mapping of old PascalCase names to new names.
- **dry_run** (<code>[bool](#bool)</code>) – Validate and preview without changing any original files.
- **render_config** (<code>[Path](#pathlib.Path) | None</code>) – Optional LandWeaver render YAML with manifest step references.

**Raises:**

- <code>[MigrationError](#LiteBuild.tools.rename_build_steps.MigrationError)</code> – If the migration cannot be completed safely.

##### `LiteBuild.tools.rename_build_steps.migrate_render_only`

```python
migrate_render_only(render_config, mapping_path, *, build_path=None, dry_run=False)
```

Rename render-manifest identifiers without modifying build or state files.

**Parameters:**

- **render_config** (<code>[Path](#pathlib.Path)</code>) – LandWeaver render YAML to update.
- **mapping_path** (<code>[Path](#pathlib.Path)</code>) – YAML rename mapping.
- **build_path** (<code>[Path](#pathlib.Path) | None</code>) – Optional already-renamed LiteBuild YAML, read only, for
authoritative Cerberus and direct-dependency validation.
- **dry_run** (<code>[bool](#bool)</code>) – Validate and show changes without writing files.

**Raises:**

- <code>[MigrationError](#LiteBuild.tools.rename_build_steps.MigrationError)</code> – If preflight, backup, or verification fails.

### `LiteBuild.validate_environment`

Validate project command-line tool.

validate_environment is a stand-alone CLI tool which verifies that an execution environment contains the  binaries and versions required by a
project. Requirements and version-discovery rules are declared in YAML.

**Classes:**

- [**BoundedCommandRunner**](#LiteBuild.validate_environment.BoundedCommandRunner) – Run version probes with a timeout and a combined output limit.
- [**CheckDefinition**](#LiteBuild.validate_environment.CheckDefinition) – Validated probe for a capability or driver (exit code 0 test).
- [**CommandOutput**](#LiteBuild.validate_environment.CommandOutput) – Bounded output captured from a completed version command.
- [**ConfigLoader**](#LiteBuild.validate_environment.ConfigLoader) – Load and strictly validate environment configuration files.
- [**ConfigurationError**](#LiteBuild.validate_environment.ConfigurationError) – Raised when invocation or configuration data is invalid.
- [**EnvironmentValidator**](#LiteBuild.validate_environment.EnvironmentValidator) – Probe and validate every configured environment requirement.
- [**MarkerFile**](#LiteBuild.validate_environment.MarkerFile) – Manage the validation marker file.
- [**RequirementFailure**](#LiteBuild.validate_environment.RequirementFailure) – A single failed environment requirement.
- [**SystemValidationError**](#LiteBuild.validate_environment.SystemValidationError) – Raised when a system error prevents reliable validation.
- [**ToolDefinition**](#LiteBuild.validate_environment.ToolDefinition) – Validated instructions for probing one external tool.
- [**UniqueKeyLoader**](#LiteBuild.validate_environment.UniqueKeyLoader) – YAML loader that rejects duplicate mapping keys and merge keys.
- [**ValidationConfig**](#LiteBuild.validate_environment.ValidationConfig) – Validated tool definitions, project requirements, and capability checks.

**Functions:**

- [**main**](#LiteBuild.validate_environment.main) – Run the environment validator command.

**Attributes:**

- [**ALLOWED_VERSION_ARGUMENTS**](#LiteBuild.validate_environment.ALLOWED_VERSION_ARGUMENTS) – 
- [**CHECKS_SECTION**](#LiteBuild.validate_environment.CHECKS_SECTION) – 
- [**COMMAND_NAME_PATTERN**](#LiteBuild.validate_environment.COMMAND_NAME_PATTERN) – 
- [**COMMAND_TIMEOUT_SECONDS**](#LiteBuild.validate_environment.COMMAND_TIMEOUT_SECONDS) – 
- [**EXIT_CONFIGURATION_ERROR**](#LiteBuild.validate_environment.EXIT_CONFIGURATION_ERROR) – 
- [**EXIT_REQUIREMENT_FAILURE**](#LiteBuild.validate_environment.EXIT_REQUIREMENT_FAILURE) – 
- [**EXIT_SUCCESS**](#LiteBuild.validate_environment.EXIT_SUCCESS) – 
- [**EXPECTED_CHECK_FIELDS**](#LiteBuild.validate_environment.EXPECTED_CHECK_FIELDS) – 
- [**EXPECTED_TOOL_FIELDS**](#LiteBuild.validate_environment.EXPECTED_TOOL_FIELDS) – 
- [**MAXIMUM_CONFIG_FILES**](#LiteBuild.validate_environment.MAXIMUM_CONFIG_FILES) – 
- [**MAXIMUM_OUTPUT_BYTES**](#LiteBuild.validate_environment.MAXIMUM_OUTPUT_BYTES) – 
- [**MINIMUM_CONFIG_FILES**](#LiteBuild.validate_environment.MINIMUM_CONFIG_FILES) – 
- [**OUTPUT_CHUNK_BYTES**](#LiteBuild.validate_environment.OUTPUT_CHUNK_BYTES) – 
- [**PROCESS_POLL_SECONDS**](#LiteBuild.validate_environment.PROCESS_POLL_SECONDS) – 
- [**REQUIRES_SECTION**](#LiteBuild.validate_environment.REQUIRES_SECTION) – 
- [**THREAD_JOIN_SECONDS**](#LiteBuild.validate_environment.THREAD_JOIN_SECONDS) – 
- [**TOOLS_SECTION**](#LiteBuild.validate_environment.TOOLS_SECTION) – 
- [**VERSION_GROUP**](#LiteBuild.validate_environment.VERSION_GROUP) – 

#### `LiteBuild.validate_environment.ALLOWED_VERSION_ARGUMENTS`

```python
ALLOWED_VERSION_ARGUMENTS = frozenset({'--version', '-version', '-V', 'version'})
```

#### `LiteBuild.validate_environment.BoundedCommandRunner`

Run version probes with a timeout and a combined output limit.

**Functions:**

- [**run**](#LiteBuild.validate_environment.BoundedCommandRunner.run) – Execute one bounded two-token version command.

##### `LiteBuild.validate_environment.BoundedCommandRunner.run`

```python
run(executable, arguments)
```

Execute one bounded two-token version command.

**Parameters:**

- **executable** (<code>[str](#str)</code>) – Resolved executable path.
- **argument** – Approved version argument.

**Returns:**

- <code>[CommandOutput](#LiteBuild.validate_environment.CommandOutput)</code> – Captured command status and bounded output.

**Raises:**

- <code>[SystemValidationError](#LiteBuild.validate_environment.SystemValidationError)</code> – If process management fails unexpectedly.

#### `LiteBuild.validate_environment.CHECKS_SECTION`

```python
CHECKS_SECTION = 'checks'
```

#### `LiteBuild.validate_environment.COMMAND_NAME_PATTERN`

```python
COMMAND_NAME_PATTERN = re.compile('^[A-Za-z0-9][A-Za-z0-9._+-]*$')
```

#### `LiteBuild.validate_environment.COMMAND_TIMEOUT_SECONDS`

```python
COMMAND_TIMEOUT_SECONDS = 5.0
```

#### `LiteBuild.validate_environment.CheckDefinition`

```python
CheckDefinition(name, command, arguments, help=None)
```

Validated probe for a capability or driver (exit code 0 test).

**Attributes:**

- [**arguments**](#LiteBuild.validate_environment.CheckDefinition.arguments) (<code>[tuple](#tuple)[[str](#str), ...]</code>) – 
- [**command**](#LiteBuild.validate_environment.CheckDefinition.command) (<code>[str](#str)</code>) – 
- [**help**](#LiteBuild.validate_environment.CheckDefinition.help) (<code>[str](#str) | None</code>) – 
- [**name**](#LiteBuild.validate_environment.CheckDefinition.name) (<code>[str](#str)</code>) – 

##### `LiteBuild.validate_environment.CheckDefinition.arguments`

```python
arguments: tuple[str, ...]
```

##### `LiteBuild.validate_environment.CheckDefinition.command`

```python
command: str
```

##### `LiteBuild.validate_environment.CheckDefinition.help`

```python
help: str | None = None
```

##### `LiteBuild.validate_environment.CheckDefinition.name`

```python
name: str
```

#### `LiteBuild.validate_environment.CommandOutput`

```python
CommandOutput(return_code, stdout, stderr, timed_out=False, output_limit_exceeded=False)
```

Bounded output captured from a completed version command.

**Attributes:**

- [**output_limit_exceeded**](#LiteBuild.validate_environment.CommandOutput.output_limit_exceeded) (<code>[bool](#bool)</code>) – 
- [**return_code**](#LiteBuild.validate_environment.CommandOutput.return_code) (<code>[int](#int)</code>) – 
- [**stderr**](#LiteBuild.validate_environment.CommandOutput.stderr) (<code>[bytes](#bytes)</code>) – 
- [**stdout**](#LiteBuild.validate_environment.CommandOutput.stdout) (<code>[bytes](#bytes)</code>) – 
- [**timed_out**](#LiteBuild.validate_environment.CommandOutput.timed_out) (<code>[bool](#bool)</code>) – 

##### `LiteBuild.validate_environment.CommandOutput.output_limit_exceeded`

```python
output_limit_exceeded: bool = False
```

##### `LiteBuild.validate_environment.CommandOutput.return_code`

```python
return_code: int
```

##### `LiteBuild.validate_environment.CommandOutput.stderr`

```python
stderr: bytes
```

##### `LiteBuild.validate_environment.CommandOutput.stdout`

```python
stdout: bytes
```

##### `LiteBuild.validate_environment.CommandOutput.timed_out`

```python
timed_out: bool = False
```

#### `LiteBuild.validate_environment.ConfigLoader`

Load and strictly validate environment configuration files.

**Functions:**

- [**load**](#LiteBuild.validate_environment.ConfigLoader.load) – 

##### `LiteBuild.validate_environment.ConfigLoader.load`

```python
load(paths)
```

#### `LiteBuild.validate_environment.ConfigurationError`

Bases: <code>[ValueError](#ValueError)</code>

Raised when invocation or configuration data is invalid.

#### `LiteBuild.validate_environment.EXIT_CONFIGURATION_ERROR`

```python
EXIT_CONFIGURATION_ERROR = 2
```

#### `LiteBuild.validate_environment.EXIT_REQUIREMENT_FAILURE`

```python
EXIT_REQUIREMENT_FAILURE = 1
```

#### `LiteBuild.validate_environment.EXIT_SUCCESS`

```python
EXIT_SUCCESS = 0
```

#### `LiteBuild.validate_environment.EXPECTED_CHECK_FIELDS`

```python
EXPECTED_CHECK_FIELDS = frozenset({'command', 'arguments', 'help'})
```

#### `LiteBuild.validate_environment.EXPECTED_TOOL_FIELDS`

```python
EXPECTED_TOOL_FIELDS = frozenset({'command', 'version_argument', 'match_pattern'})
```

#### `LiteBuild.validate_environment.EnvironmentValidator`

```python
EnvironmentValidator(*, verbose=False, output=sys.stdout, runner=None)
```

Probe and validate every configured environment requirement.

**Functions:**

- [**validate**](#LiteBuild.validate_environment.EnvironmentValidator.validate) – 

**Parameters:**

- **verbose** (<code>[bool](#bool)</code>) – Whether to print successful probe details.
- **output** (<code>[TextIO](#typing.TextIO)</code>) – Destination for verbose progress.
- **runner** (<code>[BoundedCommandRunner](#LiteBuild.validate_environment.BoundedCommandRunner) | None</code>) – Optional command runner supplied for testing.

##### `LiteBuild.validate_environment.EnvironmentValidator.validate`

```python
validate(config)
```

#### `LiteBuild.validate_environment.MAXIMUM_CONFIG_FILES`

```python
MAXIMUM_CONFIG_FILES = 3
```

#### `LiteBuild.validate_environment.MAXIMUM_OUTPUT_BYTES`

```python
MAXIMUM_OUTPUT_BYTES = 64 * 1024
```

#### `LiteBuild.validate_environment.MINIMUM_CONFIG_FILES`

```python
MINIMUM_CONFIG_FILES = 1
```

#### `LiteBuild.validate_environment.MarkerFile`

```python
MarkerFile(path)
```

Manage the validation marker file.

**Functions:**

- [**create_atomic**](#LiteBuild.validate_environment.MarkerFile.create_atomic) – Atomically create an empty marker after successful validation.
- [**path_type**](#LiteBuild.validate_environment.MarkerFile.path_type) – Argparse-compatible type converter for marker file paths.
- [**remove_existing**](#LiteBuild.validate_environment.MarkerFile.remove_existing) – Delete a previous marker before any configuration work begins.

**Attributes:**

- [**path**](#LiteBuild.validate_environment.MarkerFile.path) (<code>[Path](#pathlib.Path) | None</code>) – Return the requested marker path.

**Parameters:**

- **path** (<code>[Path](#pathlib.Path) | None</code>) – Requested marker path, or ``None`` when disabled.

##### `LiteBuild.validate_environment.MarkerFile.create_atomic`

```python
create_atomic()
```

Atomically create an empty marker after successful validation.

##### `LiteBuild.validate_environment.MarkerFile.path`

```python
path: Path | None
```

Return the requested marker path.

##### `LiteBuild.validate_environment.MarkerFile.path_type`

```python
path_type(value)
```

Argparse-compatible type converter for marker file paths.

##### `LiteBuild.validate_environment.MarkerFile.remove_existing`

```python
remove_existing()
```

Delete a previous marker before any configuration work begins.

**Raises:**

- <code>[SystemValidationError](#LiteBuild.validate_environment.SystemValidationError)</code> – If the path is unsafe or cannot be removed.

#### `LiteBuild.validate_environment.OUTPUT_CHUNK_BYTES`

```python
OUTPUT_CHUNK_BYTES = 4 * 1024
```

#### `LiteBuild.validate_environment.PROCESS_POLL_SECONDS`

```python
PROCESS_POLL_SECONDS = 0.01
```

#### `LiteBuild.validate_environment.REQUIRES_SECTION`

```python
REQUIRES_SECTION = 'requires'
```

#### `LiteBuild.validate_environment.RequirementFailure`

```python
RequirementFailure(tool_name, reason)
```

A single failed environment requirement.

**Attributes:**

- [**reason**](#LiteBuild.validate_environment.RequirementFailure.reason) (<code>[str](#str)</code>) – 
- [**tool_name**](#LiteBuild.validate_environment.RequirementFailure.tool_name) (<code>[str](#str)</code>) – 

##### `LiteBuild.validate_environment.RequirementFailure.reason`

```python
reason: str
```

##### `LiteBuild.validate_environment.RequirementFailure.tool_name`

```python
tool_name: str
```

#### `LiteBuild.validate_environment.SystemValidationError`

Bases: <code>[RuntimeError](#RuntimeError)</code>

Raised when a system error prevents reliable validation.

#### `LiteBuild.validate_environment.THREAD_JOIN_SECONDS`

```python
THREAD_JOIN_SECONDS = 1.0
```

#### `LiteBuild.validate_environment.TOOLS_SECTION`

```python
TOOLS_SECTION = 'tools'
```

#### `LiteBuild.validate_environment.ToolDefinition`

```python
ToolDefinition(command, version_argument, match_pattern)
```

Validated instructions for probing one external tool.

**Attributes:**

- [**command**](#LiteBuild.validate_environment.ToolDefinition.command) (<code>[str](#str)</code>) – Bare executable name resolved through ``PATH``.
- [**version_argument**](#LiteBuild.validate_environment.ToolDefinition.version_argument) (<code>[str](#str)</code>) – Approved argument used to request a version.
- [**match_pattern**](#LiteBuild.validate_environment.ToolDefinition.match_pattern) (<code>[Pattern](#typing.Pattern)[[str](#str)]</code>) – Compiled expression containing one ``version`` group.

##### `LiteBuild.validate_environment.ToolDefinition.command`

```python
command: str
```

##### `LiteBuild.validate_environment.ToolDefinition.match_pattern`

```python
match_pattern: Pattern[str]
```

##### `LiteBuild.validate_environment.ToolDefinition.version_argument`

```python
version_argument: str
```

#### `LiteBuild.validate_environment.UniqueKeyLoader`

Bases: <code>[SafeLoader](#yaml.SafeLoader)</code>

YAML loader that rejects duplicate mapping keys and merge keys.

#### `LiteBuild.validate_environment.VERSION_GROUP`

```python
VERSION_GROUP = 'version'
```

#### `LiteBuild.validate_environment.ValidationConfig`

```python
ValidationConfig(tools, requires, checks)
```

Validated tool definitions, project requirements, and capability checks.

**Attributes:**

- [**checks**](#LiteBuild.validate_environment.ValidationConfig.checks) (<code>[dict](#dict)[[str](#str), [CheckDefinition](#LiteBuild.validate_environment.CheckDefinition)]</code>) – 
- [**requires**](#LiteBuild.validate_environment.ValidationConfig.requires) (<code>[dict](#dict)[[str](#str), [SpecifierSet](#packaging.specifiers.SpecifierSet)]</code>) – 
- [**tools**](#LiteBuild.validate_environment.ValidationConfig.tools) (<code>[dict](#dict)[[str](#str), [ToolDefinition](#LiteBuild.validate_environment.ToolDefinition)]</code>) – 

##### `LiteBuild.validate_environment.ValidationConfig.checks`

```python
checks: dict[str, CheckDefinition]
```

##### `LiteBuild.validate_environment.ValidationConfig.requires`

```python
requires: dict[str, SpecifierSet]
```

##### `LiteBuild.validate_environment.ValidationConfig.tools`

```python
tools: dict[str, ToolDefinition]
```

#### `LiteBuild.validate_environment.main`

```python
main(argv=None, *, output=sys.stdout, error_output=sys.stderr)
```

Run the environment validator command.

**Parameters:**

- **argv** (<code>[Sequence](#typing.Sequence)[[str](#str)] | None</code>) – Optional arguments excluding the program name.
- **output** (<code>[TextIO](#typing.TextIO)</code>) – Destination for verbose output.
- **error_output** (<code>[TextIO](#typing.TextIO)</code>) – Destination for errors.

**Returns:**

- <code>[int](#int)</code> – ``0`` for success, ``1`` for collected requirement failures, or ``2``
- <code>[int](#int)</code> – for invalid invocation, invalid configuration, or a system error.

