import difflib
from enum import Enum, auto
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile

from platformdirs import PlatformDirs
import time
from typing import Dict, List, Optional, Protocol

from YMLEditor.yaml_reader import ConfigLoader

from LiteBuild.build_executor import BuildExecutor
from LiteBuild.build_logger import BuildLogger, get_logger, setup_logger
from LiteBuild.build_planner import BuildPlanner
from LiteBuild.build_reporter import BuildReporter
from LiteBuild.schema import BUILD_SCHEMA, LiteBuildValidator, YAMLSection
from LiteBuild.namespace_resolver import NamespaceResolver
from LiteBuild.status_emitter import StatusEmitter, emit_status
from LiteBuild.status_message import BuildFinish, BuildStart, BuildStopped, ProfileFinish, ProfileStart



STATE_DIRECTORY = PlatformDirs("LiteBuild", appauthor=False).user_state_path
STATE_FILE_VERSION = 1  # Reserved for future compatibility handling.
_STATE_PATH_HASH_LENGTH = 10


def _sanitize_state_component(value: str) -> str:
    """Return a filesystem-safe component for a LiteBuild state filename."""
    sanitized = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip())
    sanitized = sanitized.strip("._-")
    return sanitized or "unnamed"


def get_state_file(config_filepath: str | Path, profile_name: str = "") -> Path:
    """Return the canonical state-file path for one config/profile context.

    State identity is defined by the canonical absolute path of the LiteBuild
    configuration plus the selected profile. A profile-less build uses the
    LiteBuild-reserved context name ``_default``.
    """
    config_path = Path(config_filepath).expanduser().resolve()
    canonical_path = os.path.normcase(str(config_path))
    path_hash = hashlib.sha256(canonical_path.encode("utf-8")).hexdigest()[
        :_STATE_PATH_HASH_LENGTH
    ]

    config_name = _sanitize_state_component(config_path.stem)

    if profile_name:
        if profile_name.startswith("_"):
            raise ValueError(
                "Profile names beginning with '_' are reserved by LiteBuild."
            )
        context_name = _sanitize_state_component(profile_name)
    else:
        context_name = "_default"
        print("[BUILD_ENGINE] WARNING - no profile name")

    filename = f"path_{path_hash}_{config_name}_{context_name}.json"
    return STATE_DIRECTORY / filename


class StopTokenProtocol(Protocol):
    """Minimal cooperative-stop contract consumed by the build engine."""

    @property
    def stop_requested(self) -> bool:
        """Return whether no additional build steps should be started."""
        ...


class BuildResult(Enum):
    """Outcome of one LiteBuild profile build."""

    COMPLETED = auto()
    STOPPED = auto()
    FAILED = auto()



class StateFileStatus(Enum):
    """How the state file was found; independent of its optional version field."""

    MISSING = auto()
    OBSOLETE = auto()
    CURRENT = auto()


class BuildEngine:
    """High-level facade for planning and executing LiteBuild workflows."""

    def __init__(
        self,
        config_data: dict,
        config_filepath: str | Path | None = None,
        max_workers: int = 4,
        cli_vars: Optional[Dict] = None,
    ):
        """Initialize the build engine and apply command-line overrides."""
        if cli_vars:
            for reference, value in cli_vars.items():
                namespace, separator, key = reference.partition(".")
                if not separator or namespace not in {"VARS", "DIR", "PROJECT"}:
                    raise ValueError(
                        f"Invalid CLI override {reference!r}: expected VARS.NAME, "
                        "DIR.NAME, or PROJECT.NAME; BUILD is read-only.")
                if namespace == "PROJECT" and key not in config_data.get("PROJECT", {}):
                    raise ValueError(f"Unknown PROJECT override: {reference}")
                config_data.setdefault(namespace, {})[key] = value

        self.max_workers = max_workers
        self.config = config_data
        self.config_filepath = (
            Path(config_filepath).expanduser().resolve()
            if config_filepath is not None
            else None
        )

        input_dir = NamespaceResolver({
            "PROJECT": config_data.get("PROJECT", {}),
            "DIR": config_data.get("DIR", {}),
            "VARS": config_data.get("VARS", {}),
            "BUILD": {"profile_name": ""},
        }).resolve(config_data.get("DIR", {}).get("INPUT", ""), location="DIR.INPUT")
        if input_dir:
            path = Path(input_dir)
            if not path.exists():
                raise FileNotFoundError(
                    "Configuration error: DIR.INPUT does not exist.\n"
                    f"  Path: {path.absolute()}"
                )
            if not path.is_dir():
                raise FileNotFoundError(
                    "Configuration error: DIR.INPUT is not a directory.\n"
                    f"  Path: {path.absolute()}"
                )

    @classmethod
    def from_file(
        cls,
        config_filepath: str,
        max_workers: int | None = None,
        cli_vars: Optional[Dict] = None,
    ):
        """Create a BuildEngine from a validated LiteBuild configuration file.

        ``max_workers`` is optional for read-only operations such as profile
        discovery and workflow description. Build execution requires it.
        """
        loader = ConfigLoader(BUILD_SCHEMA, validator_class=LiteBuildValidator)
        config_data = loader.read(config_file=Path(config_filepath), normalize=True)
        return cls(
            config_data,
            config_filepath=config_filepath,
            max_workers=max_workers,
            cli_vars=cli_vars,
        )

    def execute(
        self,
        final_step_name: str,
        profile_name: str = "",
        logger: Optional[BuildLogger] = None,
        status_emitter: Optional[StatusEmitter] = None,
        force_rebuild: bool = False,
        profile_index: int = 1,
        profile_total: int = 1,
        stop_token: StopTokenProtocol | None = None,
    ) -> BuildResult:
        """Plan and execute one LiteBuild build.

        Human-readable diagnostic output is written through ``BuildLogger``.
        Structured build state is emitted independently through ``StatusEmitter``.

        Profile/group lifecycle messages are owned by the higher-level
        orchestration layer. This method owns the build envelope and delegates
        step-level status to ``BuildExecutor``.

        A cooperative stop request prevents the executor from dispatching new
        steps while allowing already-running steps to finish. The returned
        ``BuildResult`` distinguishes that condition from build failure.

        Args:
            stop_token: Optional cooperative-stop state shared with the caller
                and ``BuildExecutor``.

        Raises:
            RuntimeError: If execution is requested without ``max_workers``.
        """
        if self.max_workers is None:
            self.max_workers = 4

        if logger is None:
            logger = get_logger()
        setup_logger(logger)

        build_start = time.perf_counter()

        logger.info(f"🔵 BUILD {final_step_name} for {profile_name}")

        emit_status(
            status_emitter,
            BuildStart(target=final_step_name),
        )

        result = BuildResult.FAILED
        failure_text = ""

        try:
            if self.config_filepath is None:
                raise ValueError(
                    "Build execution requires the LiteBuild configuration file path "
                    "so a unique state file can be resolved."
                )

            state_file = get_state_file(self.config_filepath, profile_name)
            state_manager = BuildStateManager(state_file)
            build_state = state_manager.load_state()
            logger.debug(
                "BUILD_PLAN STATE_STATUS "
                f"profile={profile_name or '_default'} "
                f"status={state_manager.status.name}"
            )

            planner = BuildPlanner(
                self.config,
                build_state,
                state_file_path=state_file,
            )
            # Resolve once so an optional manifest can be written before
            # planning checks the freshness of consumer INPUTS.
            resolved_workflow = planner.resolve_workflow(profile_name, final_step_name)
            self._update_profile_manifest(resolved_workflow, logger)
            plan = planner.plan_build(
                profile_name,
                final_step_name,
                resolved_workflow=resolved_workflow,
                # Missing and obsolete state have no usable command history.
                # The planner may adopt existing outputs using filesystem mtimes.
                # Only an explicit force request bypasses incremental planning.
                force_rebuild=force_rebuild,
            )

            # The planner freezes the historical estimate before any step starts.
            # The state file is profile-specific and only scheduled steps count.
            # A single missing/invalid duration selects step-count fallback.
            timing = planner.timing_estimate
            steps_to_run = tuple(step.node_name for step in plan.steps_to_run)
            emit_status(
                status_emitter,
                ProfileStart(
                    name=profile_name,
                    index=profile_index,
                    total=profile_total,
                    step_total=len(plan.steps_to_run) + len(plan.steps_to_skip),
                    step_run_total=len(plan.steps_to_run),
                    steps_to_run=steps_to_run,
                    progress_mode=timing.mode,
                    estimated_total_s=timing.estimated_total_s,
                    step_estimates_s=timing.step_estimates_s,
                ),
            )

            executor = BuildExecutor(
                state_manager,
                build_state,
                self.config,
                max_workers=self.max_workers,
                stop_token=stop_token,
            )
            execution_succeeded = executor.execute_plan(
                plan,
                logger,
                status_emitter=status_emitter,
            )

            if not execution_succeeded:
                result = BuildResult.FAILED
                failure_text = f"Build failed for target '{final_step_name}'"
            elif executor.stopped:
                result = BuildResult.STOPPED
            else:
                result = BuildResult.COMPLETED

        except (OSError, ValueError) as exc:
            failure_text = str(exc)
            logger.blank()
            logger.error(failure_text)
            result = BuildResult.FAILED

        elapsed_s = time.perf_counter() - build_start

        logger.blank()
        if result is BuildResult.COMPLETED:
            logger.info(f"✅ BUILD COMPLETE  {elapsed_s:.2f}s")
            status_text = "Done"
            status_success = True
        elif result is BuildResult.STOPPED:
            logger.info(f"■ BUILD STOPPED  {elapsed_s:.2f}s")
            status_text = "Stopped"
            # The current status messages still expose only a success boolean.
            # Step 4 adds explicit stopping/stopped protocol messages, so stopped
            # must not be represented as a failure in the interim.
            status_success = True
        else:
            status_text = failure_text or "Build failed"
            logger.info(f"🔴 BUILD FAILED  {elapsed_s:.2f}s")
            if failure_text:
                logger.info(f"   {failure_text}")
            status_success = False

        emit_status(
            status_emitter,
            ProfileFinish(
                name=profile_name,
                success=status_success,
                elapsed_s=elapsed_s,
                status_text=status_text,
            ),
        )

        if result is BuildResult.STOPPED:
            emit_status(
                status_emitter,
                BuildStopped(
                    elapsed_s=elapsed_s,
                    status_text="Stopped",
                ),
            )

        emit_status(
            status_emitter,
            BuildFinish(
                success=status_success,
                elapsed_s=elapsed_s,
                status_text=status_text,
            ),
        )

        return result

    def refresh_manifest(
        self, *, profile_name: str, final_step_name: str,
        project_root: Path,
    ) -> Path:
        """Regenerate one profile manifest without planning or executing steps.

        Args:
            profile_name: LiteBuild profile to resolve.
            final_step_name: Workflow consumer whose dependencies must be included.
            project_root: Root directory used to resolve workflow file paths.

        Returns:
            Path to the generated manifest.

        Raises:
            ValueError: If manifest output is not configured.
        """
        planner = BuildPlanner(self.config, {}, diagnose_rebuild=False)
        resolved = planner.resolve_workflow(profile_name, final_step_name)
        manifest_path = self._update_profile_manifest(
            resolved, get_logger(), project_root=project_root,
        )
        if manifest_path is None:
            raise ValueError("LiteBuild VARS.MANIFEST is required for manifest refresh.")
        return manifest_path

    def _update_profile_manifest(
        self, resolved_workflow, logger: BuildLogger, *,
        project_root: Path | None = None,
    ) -> Path | None:
        """Write the profile manifest if its resolved content has changed.

        Reuses the same serializer for normal builds and metadata-only refresh.
        An identical manifest retains its original filesystem modification time.
        """
        manifest_template = self.config.get(YAMLSection.VARS, {}).get("MANIFEST")
        if manifest_template is None:
            return
        if not isinstance(manifest_template, str) or not manifest_template.strip():
            raise ValueError("VARS / MANIFEST must be a non-empty filename template.")

        # Use exactly the same nested substitution helper as workflow filenames.
        from LiteBuild.command_generator import CommandGenerator

        generator = CommandGenerator({}, {})
        manifest_name = generator._resolve_nested_template(
            "VARS.MANIFEST", manifest_template, resolved_workflow.context
        )
        if not isinstance(manifest_name, str) or not manifest_name.strip():
            raise ValueError("VARS / MANIFEST must resolve to a non-empty filename.")
        if re.search(r"\{[^{}]+\}", manifest_name):
            raise ValueError(
                f"VARS / MANIFEST contains an unresolved variable: {manifest_name}"
            )

        # Normal builds use their working directory; metadata-only refresh
        # passes the project root explicitly from the manifest location.
        project_root = (project_root or Path.cwd()).resolve()
        manifest_path = Path(manifest_name)
        if not manifest_path.is_absolute():
            manifest_path = project_root / manifest_path

        # Step 4 provides the generic YAML serializer and atomic writer.
        from LiteBuild.build_manifest import BuildManifest

        status = BuildManifest.write_if_changed(
            path=manifest_path,
            resolved_workflow=resolved_workflow,
            project_root=project_root,
        )
        logger.info(f"Profile manifest: {manifest_path} ({status})")
        return manifest_path

    def get_group_list(self) -> dict:
        """Return configured profile groups."""
        return self.config.get(YAMLSection.PROFILE_GROUPS, {})

    def get_profile_list(self) -> dict:
        """Return configured profiles."""
        return self.config.get(YAMLSection.PROFILES, {})

    def has_profile(self, profile_name: str) -> bool:
        """Return whether a profile exists."""
        return profile_name in self.get_profile_list()

    def resolve_profile_group(self, group_name: str) -> List[str]:
        """Resolve a profile group to its ordered profile names.

        PROFILE_GROUPS maps group names to nonempty ordered lists of exact
        PROFILES names, allowing multiple build contexts to be selected together.

        Raises:
            ValueError: If the group is missing, empty, or references an
                undefined profile.
        """
        profile_groups = self.get_group_list()

        if group_name not in profile_groups:
            available = list(profile_groups.keys())
            matches = difflib.get_close_matches(group_name, available, n=1, cutoff=0.6)
            hint = f"\n  Did you mean '{matches[0]}'?" if matches else ""

            if available:
                available_text = "\n  - ".join(available)
                available_message = f"\nAvailable profile groups:\n  - {available_text}"
            else:
                available_message = "\nNo profile groups are configured."

            raise ValueError(
                f"Profile group '{group_name}' not found.{hint}{available_message}"
            )

        profiles = list(profile_groups[group_name])
        if not profiles:
            raise ValueError(f"Profile group '{group_name}' does not contain any profiles.")

        configured_profiles = self.get_profile_list()
        missing_profiles = [
            profile_name
            for profile_name in profiles
            if profile_name not in configured_profiles
        ]

        if missing_profiles:
            missing_text = "\n  - ".join(missing_profiles)
            raise ValueError(
                f"Profile group '{group_name}' references undefined profiles:"
                f"\n  - {missing_text}"
            )

        return profiles

    def describe(self, profile_name: str, output_format: str = "md") -> str:
        """Generate workflow documentation using the selected writer.

        Args:
            profile_name: Profile whose resolved workflow is documented.
            output_format: Document format, ``md`` or ``html``. Defaults to Markdown.

        Returns:
            Generated documentation in the requested format.
        """
        reporter = BuildReporter(self.config)
        return reporter.describe_workflow(profile_name, output_format=output_format)


class BuildStateManager:
    """Manage profile-scoped command identity, with atomic state-file writes.

    load_state() returns a mutable *step map*, not the on-disk envelope, so the
    planner and executor continue to address records by workflow step name.
    The file format is {"version": 1, "steps": {step_name: record, ...}}.
    File timestamps are never part of this state schema. An optional ``elapsed_s``
    stores the last successful execution duration for progress estimation only.
    """

    def __init__(self, state_file_path: str | Path):
        self.state_file_path = Path(state_file_path)
        self.status = StateFileStatus.MISSING

    @staticmethod
    def _is_obsolete(state: object) -> bool:
        """Recognize the legacy step-keyed format by structure, not version."""
        return (
            isinstance(state, dict)
            and "steps" not in state
            and "version" not in state
            and all(isinstance(record, dict) and "mtime" in record
                    and "hashes" in record for record in state.values())
        )

    def load_state(self) -> Dict:
        """Load current state, or return an empty step map for missing/old state.

        Obsolete state is deliberately not migrated: legacy command hashes were
        calculated from templates and cannot be compared with expanded-command
        hashes. Malformed current-schema files are rejected rather than reset.
        """
        self.status = StateFileStatus.MISSING
        if not self.state_file_path.exists():
            return {}

        try:
            with self.state_file_path.open("r", encoding="utf-8") as file_obj:
                state = json.load(file_obj)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid LiteBuild state file '{self.state_file_path}': "
                f"malformed JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
            ) from exc
        except OSError as exc:
            raise OSError(
                f"Could not read LiteBuild state file '{self.state_file_path}': {exc}"
            ) from exc

        if self._is_obsolete(state):
            self.status = StateFileStatus.OBSOLETE
            return {}

        self._validate_state(state)
        self.status = StateFileStatus.CURRENT
        # The current planner consumes nested `hashes` from its in-memory step
        # records. Keep this adapter out of the persisted file format.
        steps = state["steps"]
        for record in steps.values():
            # Bad/missing timing is harmless: it simply disables time-based
            # progress for plans that include this step. Do not invalidate
            # otherwise usable command identity or trigger a rebuild.
            self._normalize_elapsed_s(record)
            record["hashes"] = {
                "command": record["command_hash"],
                "template": hashlib.sha256(json.dumps(record["command_template"],
                                                  sort_keys=True).encode("utf-8")).hexdigest(),
                "inputs": record["input_hash"],
                "params": record["params_hash"],
            }
        return steps

    @staticmethod
    def _normalize_elapsed_s(record: dict) -> None:
        """Keep only a valid optional last-successful execution duration.

        A missing or malformed estimate must not corrupt the command-identity
        state or force a rebuild. Consumers treat an absent duration as no
        timing history and use step-count progress instead.
        """
        if "elapsed_s" not in record:
            return
        duration = record["elapsed_s"]
        if (isinstance(duration, bool)
                or not isinstance(duration, (int, float))
                or not math.isfinite(duration)
                or duration <= 0):
            record.pop("elapsed_s", None)

    def _validate_state(self, state: object) -> None:
        """Validate the new envelope and command-identity records.

        The version field is required as metadata but is not interpreted.
        """
        if not isinstance(state, dict):
            raise ValueError(
                f"Invalid LiteBuild state file '{self.state_file_path}': "
                "top-level JSON value must be an object."
            )
        version = state.get("version")
        if isinstance(version, bool) or not isinstance(version, int):
            raise ValueError(
                f"Invalid LiteBuild state file '{self.state_file_path}': "
                "'version' must be an integer."
            )
        steps = state.get("steps")
        if not isinstance(steps, dict):
            raise ValueError(
                f"Invalid LiteBuild state file '{self.state_file_path}': "
                "'steps' must be an object."
            )

        for node_name, record in steps.items():
            if not isinstance(node_name, str) or not node_name:
                raise ValueError(
                    f"Invalid LiteBuild state file '{self.state_file_path}': "
                    "every step key must be a non-empty string."
                )
            if not isinstance(record, dict):
                raise ValueError(
                    f"Invalid LiteBuild state for step '{node_name}': "
                    "record must be an object."
                )
            required = (
                "output", "command_template", "expanded_command", "command_hash",
                "input_hash", "params_hash",
            )
            missing = [name for name in required if name not in record]
            if missing:
                raise ValueError(
                    f"Invalid LiteBuild state for step '{node_name}' in "
                    f"'{self.state_file_path}': missing required field(s): "
                    + ", ".join(missing)
                )
            for name in required:
                if not isinstance(record[name], str) or (not record[name] and name not in (
                    "command_template", "expanded_command",
                )):
                    raise ValueError(
                        f"Invalid LiteBuild state for step '{node_name}' in "
                        f"'{self.state_file_path}': '{name}' must be a string"
                        + ("." if name in ("command_template", "expanded_command")
                           else " with a non-empty value.")
                    )

    def save_state(self, state: Dict) -> None:
        """Atomically save the step map in the new versioned state envelope."""
        # Strip planner-only nested-hash aliases from persisted records.
        # BuildExecutor must supply the required new fields in each record.
        steps = {name: {key: value for key, value in record.items()
                        if key != "hashes"}
                 for name, record in state.items()}
        for record in steps.values():
            self._normalize_elapsed_s(record)
        envelope = {"version": STATE_FILE_VERSION, "steps": steps}
        self._validate_state(envelope)
        self.state_file_path.parent.mkdir(parents=True, exist_ok=True)

        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.state_file_path.parent,
                prefix=f".{self.state_file_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as file_obj:
                temp_path = Path(file_obj.name)
                json.dump(envelope, file_obj, indent=2)
                file_obj.flush()
                os.fsync(file_obj.fileno())

            os.replace(temp_path, self.state_file_path)
            temp_path = None
            self.status = StateFileStatus.CURRENT
        except OSError as exc:
            raise OSError(
                f"Could not write LiteBuild state file '{self.state_file_path}': {exc}"
            ) from exc
        finally:
            if temp_path is not None:
                try:
                    temp_path.unlink(missing_ok=True)
                except OSError:
                    pass


def setup_worker_logger(logger: BuildLogger) -> None:
    """Set the process-local logger for a worker process."""
    setup_logger(logger)
