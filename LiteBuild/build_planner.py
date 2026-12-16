import difflib
import math
import os
import re
import shlex
import time
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, Tuple

import networkx as nx

from LiteBuild.build_logger import LogLevel, get_logger
from LiteBuild.command_generator import CommandGenerator
from LiteBuild.common import BuildPlan, BuildStep, ReasonCode
from LiteBuild.dependency_graph import DependencyGraph
from LiteBuild.provenance import ProvenanceAnalysis, analyze_provenance
from LiteBuild.schema import YAMLSection
from LiteBuild.namespace_resolver import NamespaceResolver


@dataclass(frozen=True)
class PlanTimingEstimate:
    """Historical timing for the scheduled work in one profile build.

    `estimated_total_s` is present only in time-based mode. The estimate is
    intentionally the sum of the last successful durations, without predicting
    parallel speedup. A missing/invalid duration selects step-count fallback.
    ``step_estimates_s`` contains a snapshot of each scheduled duration in
    time-based mode and is empty in step-count mode.
    """

    mode: str  # "time" or "steps"
    estimated_total_s: float | None
    missing_steps: tuple[str, ...] = ()
    step_estimates_s: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class ResolvedWorkflow:
    """One profile's resolved commands, execution graph, and variable context.

    Constructed before freshness checks. Pass the same object into plan_build()
    to avoid generating commands or resolving templates a second time.
    """

    profile_name: str
    final_step_name: str | None
    command_map: Dict
    execution_graph: nx.DiGraph
    context: Dict


class BuildPlanner:
    """Configure profiles that share a build workflow.

    Each profile may supply different source files, directory settings,
    variables and command options without duplicating the workflow.

    Technical:
        Analyze per-context workflow state and produce an incremental build plan.

    Configuration:
        DIR: Optional profile directory overrides. The schema accepts INPUT
            here, which replaces the global input directory for this profile.
        INPUT_FILES: List of input paths for the profile. Relative paths are
            joined to the resolved DIR.INPUT when set; absolute paths remain
            absolute. Bind the collection using ``{INPUT_FILES}`` as the
            complete value of a workflow INPUTS entry.
        VARS: Profile-specific values overriding matching global VARS names.
            Other global variables remain available.
    """

    def __init__(self, config: Dict, build_state: Dict, *,
                 diagnose_rebuild: bool = True,
                 state_file_path: str | os.PathLike | None = None):
        """Initialize the planner with the engine-loaded build-state snapshot.

        ``BuildEngine`` owns state-file loading and validation. The same in-memory
        state dictionary is subsequently handed to ``BuildExecutor``; the planner
        treats it as read-only.
        """
        self.config = config
        self.build_state = build_state
        # Read after plan_build(); BuildEngine can pass this to the status protocol.
        # It is deliberately not part of the command hash or rebuild decisions.
        self.timing_estimate = PlanTimingEstimate("steps", None)
        self.logger = get_logger()
        self._special_input_resolution: dict[str, dict[str, str]] = {}
        self.diagnose_rebuild = diagnose_rebuild
        # Provided by BuildEngine, which owns state-file selection/loading.
        self.state_file_path = os.fspath(state_file_path) if state_file_path is not None else None

    @staticmethod
    def _normalize_path(path: str) -> str:
        """Return a stable absolute path for DAG input/output comparison."""
        return os.path.normcase(
            os.path.abspath(
                os.path.normpath(
                    os.fspath(path)
                )
            )
        )


    @staticmethod
    def _validate_profile_name(profile_name: str) -> None:
        """Validate the user profile namespace used by LiteBuild state files."""
        if not profile_name:
            return

        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", profile_name):
            raise ValueError(
                f"Invalid profile name '{profile_name}'. Profile names must begin "
                "with a letter or digit and may contain only letters, digits, "
                "'.', '-', and '_'. Names beginning with '_' are reserved by LiteBuild."
            )

    @staticmethod
    def _plan_field(value: object) -> str:
        """Shell-quote fields so diagnostic events stay on one physical line."""
        return shlex.quote(str(value).replace("\r", "\\r").replace("\n", "\\n"))

    @staticmethod
    def _plan_time(value: object) -> str:
        """Format an actual LiteBuild timestamp to local time at second precision."""
        if value is None:
            return "NOT_RECORDED"
        try:
            from datetime import datetime
            return datetime.fromtimestamp(float(value)).astimezone().isoformat(timespec="seconds")
        except (ValueError, TypeError, OverflowError, OSError):
            return f"INVALID:{value!r}"

    def _plan_event(self, event: str, **fields: object) -> None:
        if not self.diagnose_rebuild:
            return
        parts = ["BUILD_PLAN", event]
        parts.extend(f"{key}={self._plan_field(value)}" for key, value in fields.items())
        self.logger.debug(" ".join(parts))

    def _plan_file(self, command: Dict, role: str, path: str,
                   reference_mtime: float | None = None,
                   comparison: str = "NOT_CHECKED",
                   *, fs_mtime: float | None = None) -> None:
        """Log the already-read filesystem mtime without repeating file I/O."""
        if not self.diagnose_rebuild:
            return
        self._plan_event(
            "FILE", profile=command.get("profile_name", ""),
            step=command["node_name"], role=role, file=os.path.abspath(path),
            fs=self._plan_time(fs_mtime), reference=self._plan_time(reference_mtime),
            reference_source="FILESYSTEM", comparison=comparison,
        )

    def _check_inputs_against_mtime(
        self,
        command: Dict,
        produced_outputs: set[str],
        reference_mtime: float,
    ) -> Tuple[ReasonCode, str]:
        """Compare each declared input mtime with the actual output file mtime."""
        for input_file in command["input_files"]:
            self.logger.debug(f"    input: {input_file}")
            try:
                input_mtime = os.path.getmtime(input_file)
            except FileNotFoundError:
                self._plan_file(command, "input", input_file, reference_mtime, "MISSING")
                normalized_input = self._normalize_path(input_file)
                if normalized_input in produced_outputs:
                    self.logger.debug("      exists: no; produced by current DAG")
                    continue
                self.logger.debug("      exists: no; not produced by current DAG")
                self._debug_decision(ReasonCode.MISSING_INPUT, input_file)
                return ReasonCode.MISSING_INPUT, input_file

            self.logger.debug(
                f"      mtime: {input_mtime:.6f} ({time.ctime(input_mtime)})"
            )
            self._plan_file(command, "input", input_file, reference_mtime,
                            "NEWER" if input_mtime > reference_mtime else "CURRENT",
                            fs_mtime=input_mtime)
            if input_mtime > reference_mtime:
                context = os.path.basename(input_file)
                self.logger.debug("      newer than output: yes")
                self._debug_decision(ReasonCode.NEWER_INPUT, context)
                return ReasonCode.NEWER_INPUT, context
            self.logger.debug("      newer than output: no")

        return ReasonCode.UP_TO_DATE, ""

    @staticmethod
    def _first_missing_path_component(path: str) -> str | None:
        """Return the first cumulative path component that does not exist."""
        candidate = Path(path)

        if candidate.is_absolute():
            current = Path(candidate.anchor)
            parts = candidate.parts[1:]
        else:
            current = Path()
            parts = candidate.parts

        for part in parts:
            current = current / part
            if not current.exists():
                return os.fspath(current)

        return None

    @staticmethod
    def _case_insensitive_match(path: str) -> str | None:
        """Return a sibling path that differs only by case, if one exists."""
        candidate = Path(path)
        parent = candidate.parent if os.fspath(candidate.parent) else Path(".")

        if not parent.is_dir():
            return None

        target_name = candidate.name.casefold()
        for child in parent.iterdir():
            if child.name.casefold() == target_name and child.name != candidate.name:
                return os.fspath(child)

        return None

    @staticmethod
    def _nearby_name_suggestion(path: str) -> str | None:
        """Suggest a close sibling for the first missing path component."""
        missing_component = BuildPlanner._first_missing_path_component(path)
        if missing_component is None:
            return None

        candidate = Path(missing_component)
        parent = candidate.parent if os.fspath(candidate.parent) else Path(".")

        if not parent.is_dir():
            return None

        matches = difflib.get_close_matches(
            candidate.name,
            [child.name for child in parent.iterdir()],
            n=1,
            cutoff=0.72,
        )
        if not matches:
            return None

        return os.fspath(parent / matches[0])

    @staticmethod
    def _duplicate_input_directory_hint(
        input_directory: str,
        original_input: str,
    ) -> str | None:
        """Return a likely corrected INPUT_FILES value for a duplicate prefix."""
        directory_name = Path(os.path.normpath(input_directory)).name
        original_parts = Path(original_input).parts

        if not directory_name or not original_parts:
            return None

        if os.path.normcase(original_parts[0]) != os.path.normcase(directory_name):
            return None

        remaining = original_parts[1:]
        return os.path.join(*remaining) if remaining else ""

    def _format_missing_input_error(self, node_name: str, input_file: str) -> str:
        """Identify a missing dependency and the configuration address to fix.

        Keep the message useful in both the LiteBuild CLI and the GUI YAML
        editor. Detailed path-resolution information belongs in DEBUG logs.
        """
        lines = [
            f"Missing required input for step '{node_name}'",
            "",
            f"Missing file: {input_file}",
        ]

        suggestion = (
            self._nearby_name_suggestion(input_file)
            or self._case_insensitive_match(input_file)
        )
        if suggestion and self._normalize_path(suggestion) != self._normalize_path(input_file):
            lines.append(f"Possible match: {suggestion}")

        special = self._special_input_resolution.get(self._normalize_path(input_file))
        lines.extend(["", "To fix:", "  1. Supply the missing file at the expected path."])

        if special is None:
            lines.extend([
                "  2. Or correct the pipeline configuration:",
                f"     WORKFLOW / {node_name} / INPUTS",
            ])
        else:
            # INPUT_FILES is resolved from INPUT_DIRECTORY in the build profile
            # or general context, not from the step's WORKFLOW / INPUTS list.
            lines.extend([
                "  2. Or correct PROFILES.<name>.INPUT_FILES / DIR.INPUT in the",
                "     pipeline configuration (or PROFILES.<name>.DIR.INPUT).",
            ])
            corrected = self._duplicate_input_directory_hint(
                special["input_directory"], special["original_input"]
            )
            if corrected is not None:
                lines.append(f"     Possible INPUT_FILES correction: {corrected or '.'}")

        lines.append("Command not run.")
        return "\n".join(lines)

    def _log_hash_changes(self, command: Dict, stored_state: Dict) -> bool:
        """Report only changed hashes; only the command hash affects planning."""
        stored_hashes = stored_state.get("hashes", {})
        current_hashes = command["hashes"]
        command_changed = stored_hashes.get("command") != current_hashes["command"]
        for name in ("command", "template", "inputs", "params"):
            old = stored_hashes.get(name)
            new = current_hashes.get(name)
            if old is not None and new is not None and old != new:
                if self.diagnose_rebuild:
                    self.logger.debug(f"BUILD_PLAN HASH step={self._plan_field(command['node_name'])} {name} changed")
        return command_changed

    def _is_step_outdated(
        self,
        command: Dict,
        produced_outputs: set[str],
        force_rebuild: bool = False,
    ) -> Tuple[ReasonCode, str]:
        """Use generated-command identity and real filesystem freshness only.

        The state loader owns distinguishing missing from obsolete state files.
        No record here means the existing output may be adopted if current.
        """
        output_path = command["output"]
        node_name = command["node_name"]
        profile_name = command.get("profile_name", "")
        self.logger.blank(level=LogLevel.DEBUG)
        self.logger.debug(f"PLAN  {node_name}")
        self.logger.debug(f"    profile: {profile_name or '<no profile>'}")

        try:
            output_mtime = os.path.getmtime(output_path)
        except FileNotFoundError:
            output_mtime = None
        output_exists = output_mtime is not None
        self._plan_file(command, "output", output_path, output_mtime,
                        fs_mtime=output_mtime)

        if force_rebuild:
            self._debug_decision(ReasonCode.FORCED)
            return ReasonCode.FORCED, ""
        if not output_exists:
            self._debug_decision(ReasonCode.MISSING_OUTPUT)
            return ReasonCode.MISSING_OUTPUT, os.path.basename(output_path)

        stored_state = self.build_state.get(node_name)
        self._debug_state_lookup(
            profile_name=profile_name, node_name=node_name, stored_state=stored_state,
        )
        if stored_state:
            if self._log_hash_changes(command, stored_state):
                self._debug_decision(ReasonCode.COMMAND_CHANGED)
                return ReasonCode.COMMAND_CHANGED, ""
        else:
            # Existing output with no usable per-step record: adopt only after
            # the filesystem freshness check. Missing-file policy is owned by
            # BuildStateManager/BuildEngine and will be integrated separately.
            command["adopt_state"] = True
            self.logger.debug("    state: no record; check filesystem for adoption")

        self.logger.debug(
            f"    output filesystem mtime: {output_mtime:.6f} ({time.ctime(output_mtime)})"
        )
        reason_code, context = self._check_inputs_against_mtime(
            command, produced_outputs, output_mtime,
        )
        if reason_code != ReasonCode.UP_TO_DATE:
            return reason_code, context
        self._debug_decision(ReasonCode.UP_TO_DATE)
        return ReasonCode.UP_TO_DATE, ""

    def _debug_decision(
        self,
        reason_code: ReasonCode,
        context: str = "",
    ) -> None:
        """Write one canonical DEBUG freshness decision."""
        decision = (
            "up to date"
            if reason_code == ReasonCode.UP_TO_DATE
            else "rebuild"
        )
        self.logger.debug(f"    decision: {decision}")
        self.logger.debug(
            f"    reason: {reason_code.status_text(context)}"
        )

    def _debug_state_lookup(
        self,
        *,
        profile_name: str,
        node_name: str,
        stored_state: Dict | None,
    ) -> None:
        """Log the exact state lookup identity and whether a record was found."""
        profile_text = profile_name or "<no profile>"
        self.logger.debug("    state:")
        self.logger.debug(f"      profile context: {profile_text}")
        self.logger.debug(f"      record key: {node_name!r}")
        self.logger.debug(
            f"      record found: {'yes' if stored_state is not None else 'no'}"
        )

    def _debug_hash_comparison(
        self,
        *,
        label: str,
        stored_value: object,
        current_value: object,
    ) -> None:
        """Log stored/current hash values without participating in the decision."""
        self.logger.debug(f"    {label}:")
        self.logger.debug(f"      stored:  {stored_value!r}")
        self.logger.debug(f"      current: {current_value!r}")
        self.logger.debug(
            f"      match: {'yes' if stored_value == current_value else 'no'}"
        )

    def _check_provenance(
        self,
        command_map: Dict,
        context: Dict,
    ) -> ProvenanceAnalysis:
        """Analyze provenance and enforce the PROJECT provenance policy.

        Provenance ambiguity is always invalid because it represents an
        ambiguous configuration. Missing provenance is controlled by
        PROJECT/PROVENANCE_CHECK: off, warn, or fail.
        """
        project_config = self.config.get(YAMLSection.PROJECT, {})
        mode = project_config.get("PROVENANCE_CHECK", "off")

        if isinstance(mode, bool):
            raise ValueError(
                "PROJECT/PROVENANCE_CHECK must be one of: off, warn, fail."
            )

        mode = str(mode).strip().lower()
        if mode not in {"off", "warn", "fail"}:
            raise ValueError(
                "PROJECT/PROVENANCE_CHECK must be one of: off, warn, fail."
            )

        provenance_config = self.config.get("PROVENANCE", {})
        analysis = analyze_provenance(
            command_map,
            provenance_config,
            context,
            resolver=lambda value, mapping: NamespaceResolver(mapping).resolve(
                value, location="PROVENANCE"),
        )

        if analysis.ambiguous:
            details = []
            for ambiguity in analysis.ambiguous:
                names = ", ".join(
                    entry.name for entry in ambiguity.matches
                )
                details.append(
                    f"  {ambiguity.path}: {names}"
                )

            raise ValueError(
                "Ambiguous provenance declarations:\n"
                + "\n".join(details)
            )

        if analysis.missing and mode == "warn":
            self.logger.info("🔸 Missing provenance:")
            for source_file in analysis.missing:
                self.logger.warning(
                    f"    {source_file}",
                    show_level=False,
                )

        if analysis.missing and mode == "fail":
            details = "\n".join(
                f"  {source_file}"
                for source_file in analysis.missing
            )
            raise ValueError(
                "Missing provenance for source files:\n"
                + details
            )

        return analysis

    def _validate_dependency_paths(
        self,
        command_map: Dict,
        build_order: list[str],
    ) -> dict[str, str]:
        """Validate resolved input/output relationships for the selected build.

        Returns a mapping of normalized output path to the step that owns it.
        """
        output_owners: dict[str, str] = {}

        for node_name, command in command_map.items():
            normalized_output = self._normalize_path(command["output"])
            existing_owner = output_owners.get(normalized_output)

            if existing_owner is not None:
                raise ValueError(
                    f"Workflow steps '{existing_owner}' and '{node_name}' "
                    f"produce the same output: {command['output']}"
                )

            output_owners[normalized_output] = node_name

            for input_file in command["input_files"]:
                if self._normalize_path(input_file) == normalized_output:
                    raise ValueError(
                        f"Workflow step '{node_name}' uses the same file as both "
                        f"input and output: {command['output']}"
                    )

        build_position = {
            node_name: index
            for index, node_name in enumerate(build_order)
        }
        warnings_emitted: set[tuple[str, str, str]] = set()

        for reader_name in build_order:
            command = command_map[reader_name]
            for input_file in command["input_files"]:
                normalized_input = self._normalize_path(input_file)
                writer_name = output_owners.get(normalized_input)

                if writer_name is None or writer_name == reader_name:
                    continue

                if build_position[writer_name] <= build_position[reader_name]:
                    continue

                warning_key = (reader_name, writer_name, normalized_input)
                if warning_key in warnings_emitted:
                    continue
                warnings_emitted.add(warning_key)

                self.logger.warning(
                    f"Workflow step '{writer_name}' writes '{input_file}', which is "
                    f"an input to earlier step '{reader_name}'. This may cause "
                    f"'{reader_name}' to rebuild on the next run."
                )

        return output_owners


    def _estimate_scheduled_timing(self, steps_to_run: list[BuildStep]) -> PlanTimingEstimate:
        """Sum valid last-success durations, or select step-count fallback.

        Only steps actually scheduled to execute are considered. Skipped and
        cached steps have no effect on either completeness or total duration.
        No filesystem calls, command edits, or state mutations occur here.
        """
        if not steps_to_run:
            return PlanTimingEstimate("steps", None)

        estimates: dict[str, float] = {}
        missing: list[str] = []
        for step in steps_to_run:
            record = self.build_state.get(step.node_name)
            duration = record.get("elapsed_s") if isinstance(record, dict) else None
            if (isinstance(duration, bool) or
                    not isinstance(duration, (int, float)) or
                    not math.isfinite(duration) or duration <= 0):
                missing.append(step.node_name)
            else:
                estimates[step.node_name] = float(duration)

        total = sum(estimates.values())
        if missing or not math.isfinite(total) or total <= 0:
            return PlanTimingEstimate("steps", None, tuple(missing))
        return PlanTimingEstimate("time", total, step_estimates_s=estimates)

    def resolve_workflow(
        self,
        profile_name: str,
        final_step_name: str | None = None,
    ) -> ResolvedWorkflow:
        """Resolve one workflow without freshness checks or filesystem writes.

        The returned data can be consumed by manifest generation and then
        reused by plan_build(). Provenance policy and freshness validation
        remain part of planning, rather than this resolution-only operation.
        """
        command_map, execution_graph, context = (
            self._generate_command_map_graph_and_context(
                profile_name,
                final_step_name,
            )
        )
        for node_name, command in command_map.items():
            command["node_name"] = node_name
            command["profile_name"] = profile_name
        return ResolvedWorkflow(
            profile_name=profile_name,
            final_step_name=final_step_name,
            command_map=command_map,
            execution_graph=execution_graph,
            context=context,
        )

    def plan_build(
        self,
        profile_name: str,
        final_step_name: str | None = None,
        force_rebuild: bool = False,
        *,
        resolved_workflow: ResolvedWorkflow | None = None,
    ) -> BuildPlan:
        """Create the incremental build plan, optionally reusing resolved data."""
        self.timing_estimate = PlanTimingEstimate("steps", None)
        if resolved_workflow is None:
            resolved_workflow = self.resolve_workflow(profile_name, final_step_name)
        elif (resolved_workflow.profile_name != profile_name or
              resolved_workflow.final_step_name != final_step_name):
            raise ValueError(
                "Resolved workflow does not match the requested profile/target: "
                f"resolved=({resolved_workflow.profile_name!r}, "
                f"{resolved_workflow.final_step_name!r}), "
                f"requested=({profile_name!r}, {final_step_name!r})."
            )

        command_map = resolved_workflow.command_map
        execution_graph = resolved_workflow.execution_graph
        context = resolved_workflow.context
        self._check_provenance(command_map, context)
        self._plan_event("START", profile=profile_name, target=final_step_name or "DEFAULT",
                         records=len(self.build_state), force=force_rebuild)
        if self.state_file_path is not None:
            self._plan_event("STATE_FILE", profile=profile_name,
                             path=os.path.abspath(self.state_file_path),
                             exists=os.path.exists(self.state_file_path),
                             modified=self._plan_time(os.path.getmtime(self.state_file_path))
                             if os.path.exists(self.state_file_path) else "MISSING")
        else:
            self._plan_event("STATE_FILE", profile=profile_name,
                             path="NOT_SUPPLIED_BY_ENGINE", records=len(self.build_state))

        self.logger.blank(level=LogLevel.DEBUG)
        self.logger.debug("BUILD STATE")
        self.logger.debug(
            f"    profile context: {profile_name or '<no profile>'}"
        )
        self.logger.debug(
            f"    records available: {len(self.build_state)}"
        )
        if self.build_state:
            self.logger.debug(
                "    lookup keys: "
                + ", ".join(repr(key) for key in sorted(self.build_state))
            )

        build_order = list(nx.topological_sort(execution_graph))
        output_owners = self._validate_dependency_paths(
            command_map,
            build_order,
        )
        produced_outputs = set(output_owners)

        initially_outdated: dict[str, tuple[ReasonCode, str]] = {}

        for node_name in build_order:
            command = command_map[node_name]
            reason_code, context = self._is_step_outdated(
                command,
                produced_outputs,
                force_rebuild=force_rebuild,
            )

            if reason_code == ReasonCode.MISSING_INPUT:
                raise FileNotFoundError(
                    self._format_missing_input_error(node_name, context)
                )

            if reason_code != ReasonCode.UP_TO_DATE:
                initially_outdated[node_name] = (reason_code, context)

        all_nodes_to_run = set(initially_outdated)
        for node_name in initially_outdated:
            all_nodes_to_run.update(
                nx.descendants(execution_graph, node_name)
            )

        steps_to_run: list[BuildStep] = []
        steps_to_skip: list[BuildStep] = []

        for node_name in build_order:
            step_command = command_map[node_name]
            description = execution_graph.nodes[node_name].get("DESCRIPTION", "")

            if node_name in all_nodes_to_run:
                reason_code, context = initially_outdated.get(
                    node_name,
                    (ReasonCode.STALE_TARGET, ""),
                )
                steps_to_run.append(
                    BuildStep(
                        node_name=node_name,
                        description=description,
                        command=step_command,
                        reason_code=reason_code,
                        context=context,
                    )
                )
            else:
                steps_to_skip.append(
                    BuildStep(
                        node_name=node_name,
                        description=description,
                        command=step_command,
                        reason_code=ReasonCode.UP_TO_DATE,
                        context="",
                    )
                )

        for node_name in build_order:
            if node_name in initially_outdated:
                reason_code, cause = initially_outdated[node_name]
                decision = "REBUILD"
                trigger = ""
            elif node_name in all_nodes_to_run:
                reason_code, cause = ReasonCode.STALE_TARGET, ""
                decision = "REBUILD"
                # Choose the immediate upstream node in the scheduled rebuild graph.
                trigger = next((parent for parent in execution_graph.predecessors(node_name)
                                if parent in all_nodes_to_run), "UNKNOWN")
            else:
                reason_code, cause = ReasonCode.UP_TO_DATE, ""
                decision, trigger = "UP_TO_DATE", ""
            self._plan_event("STEP", profile=profile_name, step=node_name,
                             decision=decision, reason=reason_code.name,
                             context=cause or "NONE", trigger=trigger or "NONE")
        self._plan_event("END", profile=profile_name, rebuild=len(all_nodes_to_run),
                         up_to_date=len(build_order)-len(all_nodes_to_run))

        # Freeze progress-mode selection for this plan. The executor may update
        # durations during execution, but that must not change this estimate.
        self.timing_estimate = self._estimate_scheduled_timing(steps_to_run)

        self._log_plan_summary(
            profile_name=profile_name,
            final_step_name=final_step_name,
            steps_to_run=steps_to_run,
            steps_to_skip=steps_to_skip,
        )

        return BuildPlan(
            steps_to_run,
            steps_to_skip,
            command_map,
            execution_graph,
        )

    def _log_plan_summary(
        self,
        *,
        profile_name: str,
        final_step_name: str | None,
        steps_to_run: list[BuildStep],
        steps_to_skip: list[BuildStep],
    ) -> None:
        """Write a concise INFO summary of the completed build plan."""
        profile_text = profile_name or "<no profile>"
        target_text = final_step_name or "<default target>"

        self.logger.debug(
            f"    Steps:   {len(steps_to_run)} to run, "
            f"{len(steps_to_skip)} up to date"
        )
        self.logger.blank()

    @staticmethod
    def get_suggestion(
        invalid_key: str,
        valid_options: list[str],
    ) -> str:
        """Return a 'Did you mean ...?' hint for a close match."""
        matches = difflib.get_close_matches(
            invalid_key,
            valid_options,
            n=1,
            cutoff=0.6,
        )
        if matches:
            return f"\n  Did you mean '{matches[0]}'?"
        return ""

    def _generate_command_map_and_graph(
        self,
        profile_name: str,
        final_step_name: str | None = None,
    ) -> Tuple[Dict, nx.DiGraph]:
        """Generate commands and the selected execution DAG."""
        command_map, execution_graph, _ = (
            self._generate_command_map_graph_and_context(
                profile_name,
                final_step_name,
            )
        )
        return command_map, execution_graph

    def _generate_command_map_graph_and_context(
        self,
        profile_name: str,
        final_step_name: str | None = None,
    ) -> tuple[Dict, nx.DiGraph, Dict]:
        """Generate commands, the selected execution DAG, and resolved context."""
        self._validate_profile_name(profile_name)

        all_profiles = self.config.get(YAMLSection.PROFILES, {})
        profile_config = {}

        if profile_name:
            if profile_name in all_profiles:
                profile_config = all_profiles[profile_name]
            else:
                available = list(all_profiles.keys())
                hint = self.get_suggestion(profile_name, available)

                if available:
                    available_text = "\n  - ".join(available)
                    available_message = (
                        f"\nAvailable profiles:\n  - {available_text}"
                    )
                else:
                    available_message = "\nNo profiles are configured."

                raise ValueError(
                    f"Profile '{profile_name}' not found."
                    f"{hint}{available_message}"
                )

        workflow_config = self.config[YAMLSection.WORKFLOW]
        graph_manager = DependencyGraph(workflow_config)
        execution_graph = graph_manager.get_execution_subgraph(
            final_step_name
        )

        project_config = self.config[YAMLSection.PROJECT]
        directory_config = dict(self.config.get(YAMLSection.DIR, {}))
        directory_config.update(profile_config.get("DIR", {}))
        # Profile variables override global project variables for this profile.
        # Preserve the original dictionaries and their other namespaces.
        variable_config = {
            **self.config.get(YAMLSection.VARS, {}),
            **profile_config.get('VARS', {}),
        }
        parameters_config = self.config[YAMLSection.PARAMETERS]
        command_gen = CommandGenerator(
            parameters_config,
            profile_config,
        )

        context = {
            "PROJECT": project_config,
            "DIR": directory_config,
            "VARS": variable_config,
            "BUILD": {"profile_name": profile_name},
        }
        resolver = NamespaceResolver(context)
        input_basenames = profile_config.get("INPUT_FILES", [])
        input_dir = resolver.resolve(directory_config.get("INPUT", ""), location="DIR.INPUT")

        self._special_input_resolution = {}

        if input_dir and input_basenames:
            resolved_input_files = []
            for filename in input_basenames:
                resolved_name = resolver.resolve(filename, location="PROFILES.INPUT_FILES")
                resolved_path = (resolved_name if os.path.isabs(resolved_name)
                                 else os.path.join(input_dir, resolved_name))
                resolved_input_files.append(resolved_path)
                self._special_input_resolution[
                    self._normalize_path(resolved_path)
                ] = {
                    "input_directory": os.fspath(input_dir),
                    "original_input": os.fspath(filename),
                }

            context["INPUT_FILES"] = resolved_input_files
        else:
            context["INPUT_FILES"] = [resolver.resolve(name, location="PROFILES.INPUT_FILES")
                                      for name in input_basenames]

        command_map: dict = {}
        resolved_outputs: dict = {}

        for node_name in nx.topological_sort(execution_graph):
            node_data = execution_graph.nodes[node_name]

            try:
                command_map[node_name] = command_gen.generate_for_node(
                    node_name,
                    node_data,
                    context,
                    resolved_outputs,
                )
            except (FileNotFoundError, ValueError) as exc:
                raise ValueError(
                    f"Error generating command for step '{node_name}': {exc}"
                ) from exc

        return command_map, execution_graph, context
