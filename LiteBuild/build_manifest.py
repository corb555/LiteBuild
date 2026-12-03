"""Serialize LiteBuild's resolved workflow as a stable, profile-scoped YAML build manifest.

It consumes the resolved command map created by BuildPlanner.
"""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
from typing import TYPE_CHECKING

import yaml

if TYPE_CHECKING:
    from LiteBuild.build_planner import ResolvedWorkflow


class BuildManifest:
    """Create a deterministic manifest and atomically update it only if changed."""

    @staticmethod
    def _normalized_path(value: str, project_root: Path) -> str:
        """Express paths under the project root relatively; retain external absolutes."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Invalid manifest file path: {value!r}")
        if "{" in value or "}" in value:
            raise ValueError(f"Unresolved placeholder in manifest file path: {value!r}")
        candidate = Path(value)
        absolute = (candidate if candidate.is_absolute() else project_root / candidate).resolve(strict=False)
        try:
            return absolute.relative_to(project_root).as_posix()
        except ValueError:
            return str(absolute)

    @classmethod
    def serialize(
        cls,
        *,
        path: str | os.PathLike,
        resolved_workflow: ResolvedWorkflow,
        project_root: str | os.PathLike,
    ) -> str:
        """Return stable YAML using existing resolved inputs and named requires."""
        root = Path(project_root).resolve()
        manifest_path = Path(path).resolve(strict=False)
        commands = resolved_workflow.command_map
        if "MANIFEST" in commands:
            raise ValueError("Workflow step 'MANIFEST' conflicts with the reserved manifest metadata key.")

        payload = {
            "MANIFEST": {
                "version": 1,
                "project_root": str(root),
                "profile": resolved_workflow.profile_name,
            }
        }
        for step_name, command in commands.items():
            if not isinstance(command, dict):
                raise ValueError(f"Invalid resolved command for step '{step_name}'.")
            inputs = command.get("input_files")
            requires = command.get("requires")
            if not isinstance(inputs, list) or not isinstance(requires, dict):
                raise ValueError(
                    f"Resolved step '{step_name}' must provide 'input_files' list "
                    "and 'requires' mapping (CommandGenerator step 1 required)."
                )
            normalized_inputs = []
            for value in inputs:
                normalized = cls._normalized_path(value, root)
                # Avoid listing the manifest as an input to its own content.
                if (Path(value) if Path(value).is_absolute() else root / value).resolve(strict=False) != manifest_path:
                    normalized_inputs.append(normalized)
            normalized_requires = {}
            for dependency, output in requires.items():
                if not isinstance(dependency, str) or not dependency:
                    raise ValueError(f"Invalid REQUIRES dependency name for step '{step_name}'.")
                normalized_requires[dependency] = cls._normalized_path(output, root)
            payload[step_name] = {"INPUTS": normalized_inputs, "REQUIRES": normalized_requires}

        return yaml.safe_dump(payload, sort_keys=False, allow_unicode=True, default_flow_style=False)

    @classmethod
    def write_if_changed(
        cls,
        *,
        path: str | os.PathLike,
        resolved_workflow: ResolvedWorkflow,
        project_root: str | os.PathLike,
    ) -> str:
        """Return 'Created', 'Updated', or 'Unchanged'; preserve mtime if identical."""
        destination = Path(path)
        content = cls.serialize(
            path=destination,
            resolved_workflow=resolved_workflow,
            project_root=project_root,
        )
        try:
            if destination.is_file() and destination.read_bytes() == content.encode("utf-8"):
                return "Unchanged"
            existed = destination.exists()
            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", newline="\n",
                    dir=destination.parent,
                    prefix=f".{destination.name}.", suffix=".tmp", delete=False,
                ) as stream:
                    temporary = Path(stream.name)
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, destination)
                temporary = None
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
            return "Updated" if existed else "Created"
        except OSError as exc:
            raise OSError(f"Could not update profile manifest '{destination}': {exc}") from exc
