from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from datetime import datetime
from difflib import get_close_matches
import math
import codecs
import multiprocessing
import queue
import threading
import os
import re
import subprocess
import time
import traceback
from typing import Any, Dict, Tuple

import networkx as nx

from LiteBuild.build_logger import BuildLogger, LogLevel, get_logger, LINE_SEPARATOR
from LiteBuild.common import BuildPlan, BuildStep
from LiteBuild.schema import YAMLSection
from LiteBuild.status_emitter import StatusEmitter, emit_status
from LiteBuild.status_message import StepFinish, StepStart, StepsSkipped, StepOutputProgress


class BuildExecutor:
    """Execute a build plan, running independent DAG steps in parallel."""

    def __init__(
        self,
        state_manager,
        build_state: Dict,
        config: Dict,
        max_workers: int,
        stop_token=None,
    ):
        self.state_manager = state_manager
        self.build_state = build_state
        self.config = config
        self.max_workers = max_workers
        self.stop_token = stop_token
        self.stopped = False

    @staticmethod
    def _state_key_for_step(step: BuildStep) -> str:
        """Return the current persisted state key used by BuildExecutor.

        Profile is logged separately as part of the logical state identity. The
        persisted key format itself is intentionally not changed here; changing
        that contract requires the planner/state-manager migration to happen at
        the same time.
        """
        return step.node_name

    @staticmethod
    def _state_record(
        command: Dict,
        *,
        elapsed_s: float | None = None,
        previous_record: Dict | None = None,
    ) -> dict[str, Any]:
        """Build command-identity state with optional successful execution timing.

        ``elapsed_s`` is historical metadata, not a rebuild trigger. A skipped
        or adopted step retains its previous valid timing; a successfully run
        step replaces it with the actual duration. Failed steps never call this.
        """
        hashes = command["hashes"]
        record: dict[str, Any] = {
            "output": command["output"],
            "command_template": command["command_template"],
            "expanded_command": command["expanded_command"],
            "command_hash": hashes["command"],
            "input_hash": hashes["inputs"],
            "params_hash": hashes["params"],
        }

        duration = elapsed_s
        if duration is None and isinstance(previous_record, dict):
            duration = previous_record.get("elapsed_s")
        if (isinstance(duration, (int, float))
                and not isinstance(duration, bool)
                and math.isfinite(duration) and duration > 0):
            record["elapsed_s"] = float(duration)

        return record

    @staticmethod
    def _snapshot_file(path: str) -> dict[str, Any]:
        """Return existence and mtime state for one dependency path."""
        exists = os.path.exists(path)
        return {
            "path": path,
            "exists": exists,
            "mtime": os.path.getmtime(path) if exists else None,
        }

    @classmethod
    def _snapshot_step_files(cls, command: Dict) -> list[dict[str, Any]]:
        """Capture current state for the inputs and declared output of one step."""
        paths = list(command.get("input_files", []))
        output_path = command.get("output")
        if output_path:
            paths.append(output_path)

        seen: set[str] = set()
        snapshots: list[dict[str, Any]] = []
        for path in paths:
            normalized = os.path.normcase(os.path.abspath(os.path.normpath(path)))
            if normalized in seen:
                continue
            seen.add(normalized)
            snapshots.append(cls._snapshot_file(path))
        return snapshots

    @staticmethod
    def _missing_input_diagnostic(input_path: str, step_name: str) -> str:
        """Explain a missing declared input using the pipeline's config address.

        The address is useful in both the YAML file and the tabbed editor. A
        similarly named file is only a suggestion, never an automatic substitute.
        """
        path = os.fspath(input_path)
        directory = os.path.dirname(path) or "."
        suggestion = None
        if os.path.isdir(directory):
            candidates = [name for name in os.listdir(directory)
                          if os.path.isfile(os.path.join(directory, name))]
            matches = get_close_matches(os.path.basename(path), candidates, n=1, cutoff=0.6)
            if matches:
                suggestion = os.path.join(directory, matches[0])

        lines = [
            f"Missing required input for step '{step_name}'",
            f"Missing file: {path}",
        ]
        if suggestion is not None:
            lines.append(f"Possible match: {suggestion}")
        lines.extend([
            "To fix:",
            "  1. Supply the missing file at the expected path.",
            "  2. Or correct the pipeline configuration:",
            f"     WORKFLOW / {step_name} / INPUTS",
            "Command not run.",
        ])
        return "\n".join(lines)

    @staticmethod
    def _validate_required_inputs(
        command: Dict, snapshots: list[dict[str, Any]], step_name: str = "<unknown>"
    ) -> str | None:
        """Reject missing declared inputs immediately before launching a command."""
        files = {entry["path"]: entry for entry in snapshots}
        for input_path in command.get("input_files", []):
            if not files[input_path]["exists"]:
                return BuildExecutor._missing_input_diagnostic(input_path, step_name)
        return None

    @staticmethod
    def _validate_completed_output(
        command: Dict,
        snapshots: list[dict[str, Any]],
        before_snapshots: list[dict[str, Any]] | None = None,
        step_name: str = "<unknown>",
    ) -> str | None:
        """Return an error if a successful command left stale or missing dependencies.

        Compare actual post-execution filesystem mtimes, never persisted state or
        rounded display timestamps. An output older than any declared input would
        immediately be scheduled again by BuildPlanner on the next build.
        """
        files = {entry["path"]: entry for entry in snapshots}
        before = {entry["path"]: entry for entry in before_snapshots or []}
        output_path = command["output"]
        output = files[output_path]
        if not output["exists"]:
            return f"Expected output was not created: {output_path}"

        output_mtime = output["mtime"]
        for input_path in command.get("input_files", []):
            item = files[input_path]
            if not item["exists"]:
                if before.get(input_path, {}).get("exists"):
                    return (
                        f"Required input disappeared while the command ran: {input_path!r}. "
                        f"Step output: {output_path!r}. Check whether the command "
                        "or a concurrently running process removed or moved this file. "
                        f"Declared at WORKFLOW / {step_name} / INPUTS."
                    )
                return (
                    f"Required input missing after execution: {input_path}. "
                    f"Declared at WORKFLOW / {step_name} / INPUTS. "
                    "Check for concurrent file changes."
                )
            if item["mtime"] > output_mtime:
                input_time = datetime.fromtimestamp(item["mtime"]).astimezone().isoformat(timespec="seconds")
                output_time = datetime.fromtimestamp(output_mtime).astimezone().isoformat(timespec="seconds")
                return (
                    "OUTPUT_OLDER_THAN_INPUT "
                    f"input={input_path!r} input_mtime={input_time} "
                    f"output={output_path!r} output_mtime={output_time}. "
                    "The next build would schedule this step again."
                )
        return None

    @staticmethod
    def _debug_file_changes(
        logger: BuildLogger,
        *,
        step_name: str,
        before: list[dict[str, Any]],
        after: list[dict[str, Any]],
    ) -> None:
        """Log dependency-file changes observed while one step executed."""
        before_by_path = {item["path"]: item for item in before}
        after_by_path = {item["path"]: item for item in after}

        logger.debug(f"    execution file changes for {step_name}:")

        changed = False
        for path in sorted(set(before_by_path) | set(after_by_path)):
            old = before_by_path.get(path, {"exists": False, "mtime": None})
            new = after_by_path.get(path, {"exists": False, "mtime": None})

            if old["exists"] == new["exists"] and old["mtime"] == new["mtime"]:
                continue

            changed = True
            if not old["exists"] and new["exists"]:
                change_text = "created"
            elif old["exists"] and not new["exists"]:
                change_text = "removed"
            else:
                change_text = "mtime changed"

            logger.debug(f"      {change_text}: {path}")
            logger.debug(
                f"        before: exists={old['exists']} mtime={old['mtime']!r}"
            )
            logger.debug(
                f"        after:  exists={new['exists']} mtime={new['mtime']!r}"
            )

        if not changed:
            logger.debug("      no tracked file changes")

    @staticmethod
    def _debug_state_write(
        logger: BuildLogger,
        *,
        step: BuildStep,
        state_key: str,
        command_hash: object,
        reason: str,
    ) -> None:
        """Log one executor-side state write without influencing persistence."""
        profile_name = step.command.get("profile_name", "")
        profile_text = profile_name or "<no profile>"
        logger.debug("    state write:")
        logger.debug(f"      profile: {profile_text}")
        logger.debug(f"      node: {step.node_name}")
        logger.debug(
            f"      logical identity: ({profile_text!r}, {step.node_name!r})"
        )
        logger.debug(f"      persisted key: {state_key!r}")
        logger.debug(f"      command hash: {command_hash!r}")
        logger.debug(f"      reason: {reason}")

    def execute_plan(
        self,
        plan: BuildPlan,
        logger: BuildLogger,
        status_emitter: StatusEmitter | None = None,
    ) -> bool:
        """Execute one profile build plan.

        Text output is written through ``BuildLogger``. Structured step state is
        emitted independently through ``StatusEmitter``.

        Steps within the same DAG generation may execute concurrently. Their
        finish messages are therefore emitted in actual completion order rather
        than start order.

        When a stop token is supplied, a stop request prevents any additional
        steps from being dispatched. Already-running steps are allowed to finish.
        At most ``max_workers`` futures are submitted at once so undispatched work
        remains under LiteBuild's control until a worker slot becomes available.
        """
        total_to_run = len(plan.steps_to_run)
        step_timings: dict[str, float] = {}
        build_start_time = time.perf_counter()

        if plan.steps_to_skip:
            skipped_names = tuple(step.node_name for step in plan.steps_to_skip)

            logger.debug(f"      UP TO DATE — {len(skipped_names)} steps:")
            logger.debug(f"    {', '.join(skipped_names)}")
            logger.blank()

            state_changed = False
            for step in plan.steps_to_skip:
                if not step.command.get("adopt_state"):
                    continue

                state_key = self._state_key_for_step(step)
                self.build_state[state_key] = self._state_record(
                    step.command,
                    previous_record=self.build_state.get(state_key),
                )
                self._debug_state_write(
                    logger,
                    step=step,
                    state_key=state_key,
                    command_hash=step.command["hashes"].get("command"),
                    reason="adopted existing up-to-date output",
                )
                state_changed = True

            if state_changed:
                self.state_manager.save_state(self.build_state)

            emit_status(
                status_emitter,
                StepsSkipped(names=skipped_names),
            )

        if not plan.steps_to_run:
            logger.info("✅ PLAN COMPLETE — nothing to rebuild")
            return True

        logger.debug(f"    {total_to_run} steps to run.")
        logger.blank()

        worker_init_info = logger.get_worker_init_info()
        initializer, initargs = (
            worker_init_info if worker_init_info else (None, ())
        )

        tasks_to_run_map = {
            step.node_name: step
            for step in plan.steps_to_run
        }
        step_indices = {
            step.node_name: index
            for index, step in enumerate(plan.steps_to_run, start=1)
        }

        # Multiprocessing workers cannot directly use the coordinator's emitter.
        # A per-build queue transports only transient progress; permanent records
        # continue through the existing file-locked BuildLogger.
        with multiprocessing.Manager() as progress_manager:
            progress_queue = progress_manager.Queue()
            progress_stop = threading.Event()

            def forward_progress() -> None:
                while not progress_stop.is_set() or not progress_queue.empty():
                    try:
                        step_name, text = progress_queue.get(timeout=0.1)
                    except queue.Empty:
                        continue
                    emit_status(status_emitter, StepOutputProgress(name=step_name, text=text))

            progress_thread = threading.Thread(target=forward_progress, daemon=True)
            progress_thread.start()
            try:
                return self._execute_generations(
                    plan, logger, status_emitter, tasks_to_run_map, step_indices,
                    total_to_run, step_timings, build_start_time, progress_queue,
                    initializer, initargs,
                )
            finally:
                progress_stop.set()
                progress_thread.join(timeout=5)

    def _execute_generations(
        self, plan, logger, status_emitter, tasks_to_run_map, step_indices,
        total_to_run, step_timings, build_start_time, progress_queue,
        initializer, initargs,
    ) -> bool:
        """Execute DAG generations; preserve the existing scheduler behavior."""
        for generation in nx.topological_generations(plan.execution_graph):
            if self._stop_requested():
                self.stopped = True
                break

            steps_this_generation = [
                tasks_to_run_map[node_name]
                for node_name in generation
                if node_name in tasks_to_run_map
            ]

            if not steps_this_generation:
                continue

            with ProcessPoolExecutor(
                max_workers=self.max_workers,
                initializer=initializer,
                initargs=initargs,
            ) as executor:
                pending_steps = iter(steps_this_generation)
                futures = {}
                generation_failed = False
                generation_exhausted = False

                def dispatch_available_steps() -> None:
                    """Fill available worker slots unless stopping was requested."""
                    nonlocal generation_exhausted

                    while len(futures) < self.max_workers and not generation_exhausted:
                        if self._stop_requested():
                            self.stopped = True
                            return

                        try:
                            step = next(pending_steps)
                        except StopIteration:
                            generation_exhausted = True
                            return

                        step_index = step_indices[step.node_name]
                        status_text = step.reason_code.status_text(step.context)
                        logger.info("")
                        logger.info(
                            f"▶️   {step.node_name} "
                            f"[{step_index}/{total_to_run}] - {status_text}"
                        )

                        emit_status(
                            status_emitter,
                            StepStart(
                                name=step.node_name,
                                index=step_index,
                                total=total_to_run,
                                status_text=status_text,
                            ),
                        )

                        future = executor.submit(
                            self._run_single_command,
                            (
                                step.node_name,
                                step.command,
                                progress_queue,
                            ),
                        )
                        futures[future] = step

                dispatch_available_steps()

                while futures:
                    done, _pending = wait(
                        tuple(futures),
                        return_when=FIRST_COMPLETED,
                    )

                    for future in done:
                        step = futures.pop(future)

                        try:
                            status, result_data = future.result()
                        except Exception as exc:
                            stack_text = traceback.format_exc().rstrip()

                            logger.blank()
                            logger.error(
                                f"Unexpected executor failure while collecting step "
                                f"'{step.node_name}': {type(exc).__name__}: {exc}"
                            )
                            logger.info(stack_text)

                            status = "FAILED"
                            result_data = {
                                "step_name": step.node_name,
                                "elapsed_time": 0.0,
                                "status_text": (
                                    f"Unexpected executor failure: "
                                    f"{type(exc).__name__}: {exc}"
                                ),
                            }

                        step_name = result_data["step_name"]
                        elapsed_s = float(result_data["elapsed_time"])
                        step_timings[step_name] = elapsed_s

                        before_snapshot = result_data.get("before_snapshot")
                        after_snapshot = result_data.get("after_snapshot")
                        if before_snapshot is not None and after_snapshot is not None:
                            self._debug_file_changes(
                                logger,
                                step_name=step_name,
                                before=before_snapshot,
                                after=after_snapshot,
                            )

                        if status == "EXECUTED":
                            logger.info(
                                f"✅ {step_name} Done — {elapsed_s:.2f}s"
                            )

                            emit_status(
                                status_emitter,
                                StepFinish(
                                    name=step_name,
                                    success=True,
                                    elapsed_s=elapsed_s,
                                    status_text="Done",
                                ),
                            )

                            state_key = self._state_key_for_step(step)
                            self.build_state[state_key] = self._state_record(
                                step.command,
                                elapsed_s=elapsed_s,
                                previous_record=self.build_state.get(state_key),
                            )
                            self._debug_state_write(
                                logger,
                                step=step,
                                state_key=state_key,
                                command_hash=step.command["hashes"]["command"],
                                reason="successful execution",
                            )
                            self.state_manager.save_state(self.build_state)

                        elif status == "FAILED":
                            generation_failed = True
                            status_text = result_data["status_text"]

                            logger.blank()
                            logger.error(f"[{step_name}] {status_text}")

                            emit_status(
                                status_emitter,
                                StepFinish(
                                    name=step_name,
                                    success=False,
                                    elapsed_s=elapsed_s,
                                    status_text=status_text,
                                ),
                            )

                    if self._stop_requested():
                        self.stopped = True
                    elif not generation_failed:
                        dispatch_available_steps()
                    else:
                        generation_exhausted = True

                if generation_failed:
                    self.state_manager.save_state(self.build_state)
                    return False

                if self.stopped:
                    break

        self.state_manager.save_state(self.build_state)

        total_build_time = time.perf_counter() - build_start_time
        self._print_timing_report(logger, step_timings, total_build_time)

        return True

    def _stop_requested(self) -> bool:
        """Return whether cooperative stop has been requested."""
        return bool(
            self.stop_token is not None
            and getattr(self.stop_token, "stop_requested", False)
        )

    @staticmethod
    def _run_single_command(
        task: Tuple[str, Dict, Any],
    ) -> Tuple[str, Dict]:
        """Run one child command and stream its diagnostic output.

        Child stdout and stderr are merged into the human-readable text log.
        Structured status is intentionally not emitted from worker processes.

        CR/LF-sensitive terminal output is normalized here so progress redraws
        do not become a flood of unrelated permanent log lines.
        """
        logger = get_logger()
        step_name, command, progress_queue = task
        output_path = command["output"]
        cmd_string = command["cmd_string"]

        before_snapshot = BuildExecutor._snapshot_step_files(command)
        start_time = time.perf_counter()

        try:
            input_error = BuildExecutor._validate_required_inputs(command, before_snapshot, step_name)
            if input_error is not None:
                return (
                    "FAILED",
                    {
                        "step_name": step_name,
                        "elapsed_time": time.perf_counter() - start_time,
                        "status_text": input_error,
                        "before_snapshot": before_snapshot,
                        "after_snapshot": before_snapshot,
                    },
                )

            logger.debug(f"    Command: {_truncate(cmd_string)}")
            process = subprocess.Popen(
                cmd_string,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=False,
                bufsize=0,
            )

            if process.stdout is None:
                raise RuntimeError("Child process stdout pipe was not created")

            _stream_tool_output(
                process.stdout,
                logger=logger,
                step_name=step_name,
                progress=lambda text: progress_queue.put((step_name, text)),
            )

            return_code = process.wait()
            elapsed_s = time.perf_counter() - start_time

            if return_code != 0:
                after_snapshot = BuildExecutor._snapshot_step_files(command)
                return (
                    "FAILED",
                    {
                        "step_name": step_name,
                        "elapsed_time": elapsed_s,
                        "status_text": f"Command failed with exit code {return_code}",
                        "before_snapshot": before_snapshot,
                        "after_snapshot": after_snapshot,
                    },
                )

            after_snapshot = BuildExecutor._snapshot_step_files(command)
            validation_error = BuildExecutor._validate_completed_output(
                command, after_snapshot, before_snapshot, step_name
            )
            if validation_error is not None:
                return (
                    "FAILED",
                    {
                        "step_name": step_name,
                        "elapsed_time": elapsed_s,
                        "status_text": validation_error,
                        "before_snapshot": before_snapshot,
                        "after_snapshot": after_snapshot,
                    },
                )

            return (
                "EXECUTED",
                {
                    "step_name": step_name,
                    "output_path": output_path,
                    "elapsed_time": elapsed_s,
                    "status_text": "Done",
                    "before_snapshot": before_snapshot,
                    "after_snapshot": after_snapshot,
                },
            )

        except Exception as exc:
            elapsed_s = time.perf_counter() - start_time
            stack_text = traceback.format_exc().rstrip()

            logger.blank()
            logger.error(
                f"tool-runner failure in step '{step_name}': "
                f"{type(exc).__name__}: {exc}"
            )
            logger.info(stack_text)

            after_snapshot = BuildExecutor._snapshot_step_files(command)
            return (
                "FAILED",
                {
                    "step_name": step_name,
                    "elapsed_time": elapsed_s,
                    "status_text": (
                        f"Unexpected tool-runner failure: "
                        f"{type(exc).__name__}: {exc}"
                    ),
                    "before_snapshot": before_snapshot,
                    "after_snapshot": after_snapshot,
                },
            )

    def _print_timing_report(
        self,
        logger: BuildLogger,
        step_timings: Dict[str, float],
        total_time: float,
    ) -> None:
        """Write a human-readable timing summary."""
        logger.blank()
        logger.info("  TIMING SUMMARY")

        sorted_steps = sorted(
            step_timings.items(),
            key=lambda item: item[1],
            reverse=True,
        )
        total_cpu_time = sum(step_timings.values())

        for step_name, duration in sorted_steps:
            percent = (duration / total_time) * 100 if total_time > 0 else 0.0
            logger.info(
                f"    {step_name:<30} "
                f"{percent:>5.1f}%   {_format_duration(duration)}"
            )

        speedup = total_cpu_time / total_time if total_time > 0 else 1.0

        logger.info(LINE_SEPARATOR)
        logger.info(
            f"    Wall time: {_format_duration(total_time)}   "
            f"Parallelism: {speedup:.1f}x"
        )


def _stream_tool_output(stream, *, logger: BuildLogger, step_name: str, progress=None) -> None:
    """Stream child output, preserving CR repaint vs LF permanent lines.

    Read binary data rather than universal-newline text streams. CRLF commits
    one ordinary log line. Bare CR replaces a transient line; no repaint goes
    into BuildLogger. Final unterminated text is retained as a normal record.
    """
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    buffer = ""
    pending_cr = False
    traceback_state = _ToolTracebackState()

    def consume(text: str) -> None:
        nonlocal buffer, pending_cr
        for char in text:
            if pending_cr:
                pending_cr = False
                if char == "\n":
                    if buffer:
                        _log_tool_line(logger, step_name, buffer, traceback_state)
                    buffer = ""
                    continue
                # Previous CR ended a terminal repaint, not a log record.
                if buffer and progress is not None:
                    progress(buffer)
                buffer = ""
            if char == "\r":
                pending_cr = True
            elif char == "\n":
                if buffer:
                    _log_tool_line(logger, step_name, buffer, traceback_state)
                buffer = ""
            else:
                buffer += char

    while True:
        chunk = stream.read(4096)
        if not chunk:
            break
        consume(decoder.decode(chunk))
    consume(decoder.decode(b"", final=True))
    if pending_cr:
        if buffer and progress is not None:
            progress(buffer)
    elif buffer:
        _log_tool_line(logger, step_name, buffer, traceback_state)


class _ToolTracebackState:
    """Track a Python traceback within one subprocess output stream.

    Python emits tracebacks as multiple unstructured lines. A standalone
    severity check identifies the header but misses its frames and diagnostics.
    After the exception line, indented continuation lines remain part of the
    traceback; the next ordinary unindented line resumes normal classification.
    """

    def __init__(self) -> None:
        self.active = False
        self.exception_seen = False

    def is_traceback_line(self, text: str) -> bool:
        stripped = text.strip()
        if stripped.startswith("Traceback (most recent call last):"):
            self.active = True
            self.exception_seen = False
            return True

        if not self.active:
            return False

        if not stripped:
            self.active = False
            self.exception_seen = False
            return False

        # Exception chaining can start another traceback after the initial one.
        if stripped.startswith((
            "During handling of the above exception, another exception occurred:",
            "The above exception was the direct cause of the following exception:",
        )):
            self.exception_seen = False
            return True

        if self.exception_seen and not text[0].isspace():
            # A new ordinary log record follows the exception and its indented
            # diagnostics. Explicit severity prefixes are handled normally too.
            self.active = False
            self.exception_seen = False
            return False

        # Python exception summaries are unindented and follow the frames.
        # Catch custom exception names as well as standard *Error classes.
        if not text[0].isspace() and re.match(r"^[\w.]+(?::|$)", text):
            self.exception_seen = True

        return True


def _log_tool_line(
    logger: BuildLogger,
    step_name: str,
    text: str,
    traceback_state: _ToolTracebackState | None = None,
) -> None:
    """Write a child-tool line, preserving traceback severity across lines."""
    if not text:
        return

    # Subprocesses use the shared line-oriented severity convention. Preserve
    # their visible prefixes (including symbol-only continuation markers), but
    # carry the detected severity into BuildLogger rather than reporting every
    # child line as INFO. Do not apply a second severity prefix.
    stripped = text.lstrip()
    if traceback_state is not None and traceback_state.is_traceback_line(text):
        severity = LogLevel.ERROR
    elif stripped.startswith(("❌", "ERROR ", "CRITICAL ")):
        severity = LogLevel.ERROR
    elif stripped.startswith(("⚠️", "⚠", "WARNING ", "WARN ")):
        severity = LogLevel.WARNING
    elif stripped == "DEBUG" or stripped.startswith("DEBUG "):
        severity = LogLevel.DEBUG
    else:
        severity = LogLevel.INFO

    # Preserve the child's detected severity. BuildLogger applies the configured
    # threshold: INFO suppresses DEBUG; DEBUG retains it without relabeling.
    logger.log(
        f"    [{step_name}] {_truncate(text)}",
        level=severity,
        show_level=False,
    )


def _format_duration(seconds: float) -> str:
    """Format an elapsed duration compactly for diagnostic text."""
    minutes = int(seconds // 60)
    remaining_seconds = seconds % 60

    if minutes:
        return f"{minutes}:{remaining_seconds:05.2f}"

    return f"{remaining_seconds:.2f}s"


def _truncate(text: str, limit: int = 600) -> str:
    """Keep the useful beginning and end of unusually long log text."""
    if len(text) <= limit:
        return text

    keep = int(limit * 0.4)
    omitted_count = len(text) - (keep * 2)

    return (
        f"{text[:keep]}"
        f"[... {omitted_count} chars truncated...]"
        f"{text[-keep:]}"
    )
