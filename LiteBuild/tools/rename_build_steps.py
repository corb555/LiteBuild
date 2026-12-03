"""Safely rename LiteBuild workflow steps and profile-scoped state keys.

The utility uses LiteBuild's authoritative Cerberus configuration loader and
state-file naming/validation. It never executes a build or recalculates hashes.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import stat
import textwrap
import tempfile
from datetime import datetime, timezone
from typing import Any

from ruamel.yaml import YAML

OLD_PATTERN = re.compile(r"^[A-Z][A-Za-z0-9]*$")
NEW_PATTERN = re.compile(r"^[A-Z][A-Za-z0-9]*(?:-[A-Z][A-Za-z0-9]*)?$")
STEP_SECTION = "WORKFLOW"
PROFILE_SECTION = "PROFILES"
# These values describe execution rather than step references; never rewrite them.
OPAQUE_FIELDS = frozenset({"COMMAND", "DESCRIPTION", "OUTPUT", "INPUTS", "RULE", "DASH", "UNQUOTED_PARAMS", "NO_INPUTS"})


class MigrationError(Exception):
    """An unsafe or invalid migration that must not be committed."""


def _failure(code: str, problem: str, *, context: str = "", action: str = "") -> MigrationError:
    """Create a consistently actionable migration diagnostic."""
    parts = [f"[{code}] {problem}"]
    if context:
        parts.append(context)
    if action:
        parts.append(f"Action: {action}")
    return MigrationError("\n".join(parts))


def _first_difference(before: Any, after: Any, location: str = "ROOT") -> str | None:
    """Report the first changed mapping key or scalar value with its YAML path."""
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(before.keys() | after.keys(), key=str):
            path = f"{location}/{key}"
            if key not in before:
                return f"{path}: unexpected key; proposed={after[key]!r}"
            if key not in after:
                return f"{path}: missing key; original={before[key]!r}"
            difference = _first_difference(before[key], after[key], path)
            if difference:
                return difference
        return None
    if isinstance(before, list) and isinstance(after, list):
        if len(before) != len(after):
            return f"{location}: list length changed from {len(before)} to {len(after)}"
        for i, (old, new) in enumerate(zip(before, after)):
            difference = _first_difference(old, new, f"{location}[{i}]")
            if difference:
                return difference
        return None
    if type(before) is not type(after) or before != after:
        return f"{location}: original={before!r}; proposed={after!r}"
    return None


def _yaml() -> YAML:
    """Return a round-trip YAML reader preserving comments and key ordering."""
    parser = YAML(typ="rt")
    parser.preserve_quotes = True
    return parser


def _validated_config(path: Path) -> dict:
    """Read a build configuration using LiteBuild's Cerberus loader."""
    from YMLEditor.yaml_reader import ConfigLoader
    from LiteBuild.schema import BUILD_SCHEMA, LiteBuildValidator

    loader = ConfigLoader(BUILD_SCHEMA, validator_class=LiteBuildValidator)
    value = loader.read(config_file=path, normalize=True)
    if not isinstance(value, dict):
        raise MigrationError(f"Build config is not a mapping: {path}")
    return value


def _state_tools():
    """Use the canonical LiteBuild state path and state validator."""
    from LiteBuild.build_engine import BuildStateManager, StateFileStatus, get_state_file
    return BuildStateManager, StateFileStatus, get_state_file


def _mapping(path: Path) -> dict[str, str]:
    """Load and strictly validate a one-to-one identifier rename mapping."""
    parser = YAML(typ="safe")
    parser.allow_duplicate_keys = False
    try:
        with path.open(encoding="utf-8") as stream:
            obj = parser.load(stream)
    except Exception as exc:
        raise _failure(
            "MAPPING_READ", f"Cannot parse rename mapping: {path}",
            context=f"Cause: {exc}",
            action="Correct the YAML syntax and remove duplicate keys; retry --dry-run.",
        ) from exc
    if not isinstance(obj, dict) or not obj:
        raise _failure(
            "MAPPING_FORMAT", f"Rename mapping is empty or not a YAML dictionary: {path}",
            context="Expected example: CreateDEM: Dem-Canonical",
            action="Provide one OldPascalCase: NewPascalCase or Group-Name pair per line.",
        )
    result: dict[str, str] = {}
    for old, new in obj.items():
        if not isinstance(old, str) or not OLD_PATTERN.fullmatch(old):
            raise _failure(
                "MAPPING_OLD_NAME", f"Invalid old step name: {old!r}",
                context=f"Mapping: {path}; entry: {old!r}: {new!r}",
                action="Old names must use PascalCase, e.g. CreateDEM (no hyphen or underscore).",
            )
        if not isinstance(new, str) or not NEW_PATTERN.fullmatch(new):
            raise _failure(
                "MAPPING_NEW_NAME", f"Invalid new step name: {new!r}",
                context=f"Mapping: {path}; entry: {old!r}: {new!r}",
                action="Use PascalCase or PascalCase-PascalCase, e.g. DemCanonical or Dem-Canonical.",
            )
        if old == new:
            raise _failure(
                "MAPPING_NOOP", f"No-op rename: {old} -> {new}",
                context=f"Mapping: {path}",
                action="Remove unchanged entries from the mapping.",
            )
        result[old] = new
    destinations: dict[str, str] = {}
    for old, new in result.items():
        if new in destinations:
            raise _failure(
                "MAPPING_DUPLICATE", f"Duplicate rename destination: {new}",
                context=f"Mapping: {path}; entries: {destinations[new]} -> {new} and {old} -> {new}",
                action="Give each source step a unique destination name.",
            )
        destinations[new] = old
    overlap = sorted(set(result) & set(result.values()))
    if overlap:
        details = ", ".join(f"{source} -> {result[source]}" for source in result if source in overlap or result[source] in overlap)
        raise _failure(
            "MAPPING_CHAIN", f"Chained or swapped renames are unsupported: {', '.join(overlap)}",
            context=f"Mapping: {path}; related entries: {details}",
            action="Use new, previously unused destination step names.",
        )
    return result


def _rename_mapping_keys(section: Any, mapping: dict[str, str], *, label: str) -> None:
    """Rename step-keyed mappings without changing associated values.

    Args:
        section: A YAML mapping whose keys are canonical LiteBuild step IDs.
        mapping: Old-to-new step identifier mapping.
        label: Context used in actionable validation errors.

    Raises:
        MigrationError: If a new key would overwrite an existing entry.
    """
    if section is None:
        return
    if not isinstance(section, dict):
        raise _failure("PARAMETERS_FORMAT", f"{label} must be a mapping.",
                       action="Correct the step-scoped PARAMETERS section in the YAML.")
    collisions = set(mapping.values()) & (set(section) - set(mapping))
    if collisions:
        raise _failure(
            "WORKFLOW_COLLISION", f"Step-name collision in {label}: {', '.join(sorted(collisions))}",
            context="Destination is already present and is not being renamed.",
            action="Choose a different destination name or resolve the existing key before migrating.",
        )
    for old, new in mapping.items():
        if old in section:
            section.insert(list(section).index(old), new, section.pop(old))


def _rename_step_references(raw: dict, mapping: dict[str, str]) -> None:
    """Rename only schema-defined step identifiers and references.

    No arbitrary scalar values are modified. Commands, paths, descriptions,
    parameter *values*, and other data remain untouched even if their content
    coincides with a step name.
    """
    workflow = raw[STEP_SECTION]
    for step_id, step in workflow.items():
        if not isinstance(step, dict):
            raise _failure("WORKFLOW_STEP_FORMAT", f"WORKFLOW/{step_id} must be a mapping.",
                           action="Correct the step definition in the build YAML.")
        required = step.get("REQUIRES", [])
        if not isinstance(required, list):
            raise _failure("WORKFLOW_REQUIRES_FORMAT", f"WORKFLOW/{step_id}/REQUIRES must be a list.",
                           action="Provide REQUIRES as a YAML list of exact step identifiers.")
        for i, dependency in enumerate(required):
            if isinstance(dependency, str) and dependency in mapping:
                required[i] = mapping[dependency]
        _rename_mapping_keys(step.get("PARAMETERS"), mapping, label=f"WORKFLOW/{step_id}/PARAMETERS")

    for target in (raw, raw.get("PROJECT", {})):
        if isinstance(target, dict) and target.get("TARGET_STEP") in mapping:
            target["TARGET_STEP"] = mapping[target["TARGET_STEP"]]

    _rename_mapping_keys(raw.get("PARAMETERS"), mapping, label="PARAMETERS")
    profiles = raw.get(PROFILE_SECTION, {})
    if not isinstance(profiles, dict):
        raise _failure(
            "PROFILE_FORMAT", "PROFILES must be a mapping.",
            action="Correct the LiteBuild profile definitions and rerun --dry-run.",
        )
    for profile_name, profile in profiles.items():
        if not isinstance(profile, dict):
            raise _failure("PROFILE_FORMAT", f"PROFILES/{profile_name} must be a mapping.",
                           action="Correct that profile in the build YAML.")
        _rename_mapping_keys(profile.get("PARAMETERS"), mapping,
                             label=f"PROFILES/{profile_name}/PARAMETERS")


def _renamed_workflow(raw: dict, mapping: dict[str, str]) -> None:
    """Rename workflow keys and only schema-defined step references."""
    workflow = raw.get(STEP_SECTION)
    if not isinstance(workflow, dict):
        raise _failure(
            "WORKFLOW_FORMAT", "Expected a WORKFLOW mapping; sectioned workflows are not supported.",
            action="Use the flat WORKFLOW layout, or extend the migration utility before proceeding.",
        )
    missing = set(mapping) - set(workflow)
    if missing:
        raise _failure(
            "WORKFLOW_MISSING", f"Old step names absent from WORKFLOW: {', '.join(sorted(missing))}",
            context="Every mapping source must match an existing WORKFLOW key exactly.",
            action="Correct the mapping or use the original, not already-renamed, workflow.",
        )
    _rename_mapping_keys(workflow, mapping, label="WORKFLOW")
    _rename_step_references(raw, mapping)


def _workflow_rename_stats(raw: dict, mapping: dict[str, str]) -> dict[str, int]:
    """Count only actual identifier edits in the original workflow YAML.

    Args:
        raw: Parsed original LiteBuild workflow, before any renaming.
        mapping: Old-to-new step name mapping.

    Returns:
        Counts of changed definitions, dependencies, targets, and parameter keys.
    """
    workflow = raw[STEP_SECTION]
    profiles = raw.get(PROFILE_SECTION, {})

    def key_count(section: Any) -> int:
        return sum(key in mapping for key in section) if isinstance(section, dict) else 0

    return {
        "step_definitions": key_count(workflow),
        "dependencies": sum(
            dependency in mapping
            for step in workflow.values()
            if isinstance(step, dict)
            for dependency in step.get("REQUIRES", [])
            if isinstance(dependency, str)
        ),
        "targets": sum(
            isinstance(section, dict) and section.get("TARGET_STEP") in mapping
            for section in (raw, raw.get("PROJECT"))
        ),
        "global_parameters": key_count(raw.get("PARAMETERS")),
        "profile_parameters": sum(
            key_count(profile.get("PARAMETERS"))
            for profile in profiles.values()
            if isinstance(profile, dict)
        ) if isinstance(profiles, dict) else 0,
        "step_parameters": sum(
            key_count(step.get("PARAMETERS"))
            for step in workflow.values()
            if isinstance(step, dict)
        ),
    }


def _validate_only_identifier_changes(before: dict, after: dict,
                                      mapping: dict[str, str]) -> None:
    """Verify that modifications occur only at supported identifier paths.

    Rebuild the original snapshot from the migrated document, changing only
    allowed identifier positions. Unlike a generic tree-wide string walk,
    this never rewrites coincidentally matching scalar values.
    """
    restored = copy.deepcopy(after)
    reverse = {new: old for old, new in mapping.items()}
    _rename_mapping_keys(restored[STEP_SECTION], reverse, label="WORKFLOW (reverse)")
    _rename_step_references(restored, reverse)
    if _canonical(restored) != before:
        difference = _first_difference(before, _canonical(restored))
        raise _failure(
            "WORKFLOW_PRESERVATION", "Migration changed values outside step identifiers.",
            context=f"First difference: {difference or 'unknown'}",
            action="Stop and inspect this field. Do not run a build; the rename utility may have a defect.",
        )


def _canonical(value: Any) -> Any:
    """Normalize YAML objects to plain nested Python data for comparison."""
    if isinstance(value, dict):
        return {str(k): _canonical(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_canonical(v) for v in value]
    return value


def _render_config_candidate(render_path: Path, mapping: dict[str, str],
                             original_workflow: dict | None, proposed_workflow: dict | None
                             ) -> tuple[bytes, dict[str, int]]:
    """Validate and rewrite only ``manifest.step`` and ``manifest.sources`` values.

    The source-position edits preserve unrelated YAML bytes and whitespace. A
    second parse verifies the complete document was otherwise unchanged.

    Args:
        render_path: Existing LandWeaver render YAML.
        mapping: Old-to-new LiteBuild step IDs.
        original_workflow: Original LiteBuild WORKFLOW, or None in standalone mode.
        proposed_workflow: Migrated LiteBuild WORKFLOW, or None to skip
            cross-file producer and dependency validation.

    Returns:
        Proposed YAML bytes and identifier-change statistics.

    Raises:
        MigrationError: If render YAML is invalid or would contain stale producers.
    """
    try:
        source = render_path.read_text(encoding="utf-8")
        document = _yaml().load(source)
    except Exception as exc:
        raise _failure(
            "RENDER_READ", f"Cannot read or parse render configuration: {render_path}",
            context=f"Cause: {exc}",
            action="Correct --render-config YAML and retry --dry-run. No files were modified.",
        ) from exc

    manifest = document.get("manifest") if isinstance(document, dict) else None
    if not isinstance(manifest, dict):
        raise _failure(
            "RENDER_MANIFEST", f"Missing or invalid 'manifest' mapping: {render_path}",
            action="Add manifest.step and manifest.sources mappings to the render configuration.",
        )
    sources = manifest.get("sources")
    step = manifest.get("step")
    if not isinstance(step, str) or not step:
        raise _failure(
            "RENDER_STEP", f"manifest.step must be a nonempty step ID: {render_path}",
            action="Set manifest.step to the LiteBuild rendering step name.",
        )
    if not isinstance(sources, dict) or not sources:
        raise _failure(
            "RENDER_SOURCES", f"manifest.sources must be a nonempty mapping: {render_path}",
            action="Define each source name and its LiteBuild producer step.",
        )
    for name, producer in sources.items():
        if not isinstance(name, str) or not isinstance(producer, str) or not producer:
            raise _failure(
                "RENDER_SOURCE_FORMAT", f"Invalid manifest.sources entry {name!r}: {producer!r}",
                context=f"Render config: {render_path}",
                action="Every source name and producer must be a nonempty string.",
            )

    lines = source.splitlines(keepends=True)
    edits: dict[int, list[tuple[int, str, str, str]]] = {}
    counts = {"step": 0, "sources": 0}

    def add(old: str, location: tuple[int, int], field: str, category: str) -> None:
        if old not in mapping:
            return
        row, column = location
        line = lines[row]
        offset = column + (1 if line[column:column + 1] in ('"', "'") else 0)
        if line[offset:offset + len(old)] != old:
            raise _failure(
                "RENDER_LOCATION", f"Cannot safely locate {field} value {old!r}.",
                context=f"File: {render_path}; line: {row + 1}, column: {offset + 1}",
                action="Inspect the YAML scalar formatting; no files were modified.",
            )
        edits.setdefault(row, []).append((offset, old, mapping[old], field))
        counts[category] += 1

    add(step, manifest.lc.value("step"), "manifest.step", "step")
    for source_name, producer in sources.items():
        add(producer, sources.lc.value(source_name),
            f"manifest.sources.{source_name}", "sources")

    for row, replacements in edits.items():
        line = lines[row]
        for column, old, new, _field in sorted(replacements, reverse=True):
            line = line[:column] + new + line[column + len(old):]
        lines[row] = line
    proposed_bytes = "".join(lines).encode("utf-8")
    try:
        proposed_document = _yaml().load(proposed_bytes.decode("utf-8"))
    except Exception as exc:
        raise _failure(
            "RENDER_PROPOSED_INVALID", f"Renamed render YAML cannot be parsed: {render_path}",
            context=f"Cause: {exc}",
            action="Inspect the identifier positions and YAML formatting; no files were modified.",
        ) from exc
    expected = copy.deepcopy(document)
    expected_manifest = expected["manifest"]
    expected_manifest["step"] = mapping.get(step, step)
    for name, producer in sources.items():
        expected_manifest["sources"][name] = mapping.get(producer, producer)
    difference = _first_difference(_canonical(expected), _canonical(proposed_document))
    if difference:
        raise _failure(
            "RENDER_PRESERVATION", "Render configuration changed outside manifest identifiers.",
            context=f"File: {render_path}\nFirst difference: {difference}",
            action="Do not migrate. Only manifest.step and manifest.sources producer IDs may change.",
        )
    new_manifest = proposed_document["manifest"]
    new_step = new_manifest["step"]
    # A standalone render-only migration has no workflow to cross-check.
    # Validate identifier syntax and all manifest fields in that mode.
    for label, identifier in [("manifest.step", new_step), *(
            (f"manifest.sources.{name}", value)
            for name, value in new_manifest["sources"].items())]:
        if not NEW_PATTERN.fullmatch(identifier):
            raise _failure(
                "RENDER_IDENTIFIER", f"Invalid producer identifier {identifier!r} at {label}.",
                context=f"Render config: {render_path}",
                action="Use PascalCase or PascalCase-PascalCase step identifiers.",
            )
    if proposed_workflow is None:
        return proposed_bytes, counts
    if new_step not in proposed_workflow:
        raise _failure(
            "RENDER_STEP_UNKNOWN", f"Render manifest.step {new_step!r} is not a WORKFLOW step.",
            context=f"Render config: {render_path}",
            action="Correct manifest.step or add the step to the LiteBuild build workflow.",
        )
    requires = proposed_workflow[new_step].get("REQUIRES", [])
    for name, producer in new_manifest["sources"].items():
        if producer not in proposed_workflow:
            raise _failure(
                "RENDER_PRODUCER_UNKNOWN", f"Raster source {name!r} references unknown producer {producer!r}.",
                context=f"Render config: {render_path}; manifest.sources.{name}",
                action="Correct that producer to an existing WORKFLOW step, or include its old name in --mapping.",
            )
        if producer not in requires:
            raise _failure(
                "RENDER_DEPENDENCY", f"Raster source {name!r} expects producer {producer!r}, "
                f"but {new_step!r}.REQUIRES does not declare it.",
                context=f"Render config: {render_path}; manifest.sources.{name}",
                action=f"Add {producer!r} to WORKFLOW/{new_step}/REQUIRES or correct the render source mapping.",
            )
    return proposed_bytes, counts


def _validate_committed_render(path: Path, expected: bytes) -> None:
    """Verify render file contents and parseability after committing."""
    actual = path.read_bytes()
    if actual != expected:
        raise _failure("RENDER_POSTWRITE", f"Render file changed during commit: {path}",
                       action="The utility will restore the verified backup.")
    _yaml().load(actual.decode("utf-8"))


def _checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _atomic_bytes(path: Path, data: bytes, *, metadata_source: Path | None = None) -> None:
    """Replace one file atomically, using a temporary file in its directory."""
    temp: Path | None = None
    source = metadata_source or path
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.",
                                         suffix=".tmp", delete=False) as stream:
            temp = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        shutil.copystat(source, temp)
        os.replace(temp, path)
        temp = None
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def _rewrite_identifier_text(source: str, raw: dict, mapping: dict[str, str]) -> bytes:
    """Edit only located YAML step identifiers, preserving all other source bytes.

    ruamel.yaml provides exact source positions for mapping keys and list items.
    Re-serializing an entire YAML document is intentionally avoided: folded
    COMMAND scalars can lose trailing whitespace, changing command hashes.

    Args:
        source: Original workflow text, decoded as UTF-8.
        raw: Round-trip YAML document loaded from ``source``, before renaming.
        mapping: Old-to-new step identifier mapping.

    Returns:
        Encoded YAML with only identifier tokens replaced.

    Raises:
        MigrationError: If an identifier cannot be safely located in source.
    """
    lines = source.splitlines(keepends=True)
    edits: dict[int, list[tuple[int, str, str, str]]] = {}

    def add(old: str, location: tuple[int, int], field: str) -> None:
        if old not in mapping:
            return
        line_no, column = location
        line = lines[line_no]
        # YAML location points at the opening quote for a quoted identifier.
        token_col = column + (1 if line[column:column + 1] in ('"', "'") else 0)
        if line[token_col:token_col + len(old)] != old:
            raise _failure(
                "IDENTIFIER_LOCATION", f"Cannot locate {old!r} at {field}.",
                context=f"Line: {line_no + 1}, column: {token_col + 1}",
                action="Check the original workflow syntax; no files were modified.",
            )
        edits.setdefault(line_no, []).append((token_col, old, mapping[old], field))

    def mapping_keys(section: Any, field: str) -> None:
        if not isinstance(section, dict):
            return
        for key in section:
            if isinstance(key, str) and key in mapping:
                add(key, section.lc.key(key), f"{field}/{key}")

    workflow = raw[STEP_SECTION]
    mapping_keys(workflow, STEP_SECTION)
    for step_id, step in workflow.items():
        if not isinstance(step, dict):
            continue
        required = step.get("REQUIRES")
        if isinstance(required, list):
            for index, dependency in enumerate(required):
                if isinstance(dependency, str) and dependency in mapping:
                    add(dependency, required.lc.item(index),
                        f"WORKFLOW/{step_id}/REQUIRES[{index}]")
        mapping_keys(step.get("PARAMETERS"), f"WORKFLOW/{step_id}/PARAMETERS")

    for field, section in (("ROOT", raw), ("PROJECT", raw.get("PROJECT"))):
        if isinstance(section, dict):
            value = section.get("TARGET_STEP")
            if isinstance(value, str) and value in mapping:
                add(value, section.lc.value("TARGET_STEP"), f"{field}/TARGET_STEP")

    mapping_keys(raw.get("PARAMETERS"), "PARAMETERS")
    profiles = raw.get(PROFILE_SECTION, {})
    if isinstance(profiles, dict):
        for profile_name, profile in profiles.items():
            if isinstance(profile, dict):
                mapping_keys(profile.get("PARAMETERS"),
                             f"PROFILES/{profile_name}/PARAMETERS")

    for line_no, replacements in edits.items():
        line = lines[line_no]
        # Right-to-left ensures earlier source offsets remain unchanged.
        for column, old, new, field in sorted(replacements, reverse=True):
            if line[column:column + len(old)] != old:
                raise _failure(
                    "IDENTIFIER_OVERLAP", f"Identifier source changed at {field}.",
                    context=f"Line: {line_no + 1}",
                    action="Inspect the YAML formatting and rerun --dry-run.",
                )
            line = line[:column] + new + line[column + len(old):]
        lines[line_no] = line
    return "".join(lines).encode("utf-8")


def _validate_proposed_workflow(build_path: Path, content: bytes) -> None:
    """Cerberus-validate the proposed YAML from a temporary sibling file.

    The actual build file is never modified during preflight or dry-run.
    The temporary file is removed whether validation succeeds or fails.

    Args:
        build_path: Original LiteBuild configuration path.
        content: Complete proposed YAML file contents.

    Raises:
        Exception: Propagates the authoritative LiteBuild loader error.
    """
    candidate: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=build_path.parent,
            prefix=f".{build_path.stem}.rename_validate.",
            suffix=build_path.suffix, delete=False,
        ) as stream:
            candidate = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        _validated_config(candidate)
    finally:
        if candidate is not None:
            candidate.unlink(missing_ok=True)


def _profile_names(config: dict) -> list[str]:
    """Discover every configured profile and an existing default state separately."""
    profiles = config.get(PROFILE_SECTION, {})
    if not isinstance(profiles, dict):
        raise _failure(
            "PROFILE_FORMAT", "PROFILES must be a mapping.",
            action="Correct the LiteBuild profile definitions and rerun --dry-run.",
        )
    return list(profiles)


def migrate_render_only(render_config: Path, mapping_path: Path, *,
                        build_path: Path | None = None,
                        dry_run: bool = False) -> None:
    """Rename render-manifest identifiers without modifying build or state files.

    Args:
        render_config: LandWeaver render YAML to update.
        mapping_path: YAML rename mapping.
        build_path: Optional already-renamed LiteBuild YAML, read only, for
            authoritative Cerberus and direct-dependency validation.
        dry_run: Validate and show changes without writing files.

    Raises:
        MigrationError: If preflight, backup, or verification fails.
    """
    try:
        render_config = render_config.expanduser().resolve(strict=True)
        mapping_path = mapping_path.expanduser().resolve(strict=True)
        if build_path is not None:
            build_path = build_path.expanduser().resolve(strict=True)
    except OSError as exc:
        raise _failure("INPUT_MISSING", f"Cannot find render, mapping or build file: {exc}",
                       action="Check the supplied file paths and retry --dry-run.") from exc
    if render_config == mapping_path or (build_path is not None and
            render_config == build_path):
        raise _failure("RENDER_PATH_COLLISION", "Render config must differ from mapping and build files.",
                       action="Supply separate YAML files.")
    mapping = _mapping(mapping_path)
    workflow = None
    if build_path is not None:
        try:
            workflow = _validated_config(build_path)[STEP_SECTION]
        except Exception as exc:
            raise _failure("WORKFLOW_INVALID", f"Already-renamed workflow failed Cerberus validation: {build_path}",
                           context=f"Cause: {exc}",
                           action="Correct the build configuration; no files were modified.") from exc
        unmigrated = sorted(key for key in mapping if key in workflow)
        if unmigrated:
            raise _failure("WORKFLOW_NOT_MIGRATED", "Workflow still has original step identifiers.",
                           context=f"Build: {build_path}\nOld names: {', '.join(unmigrated)}",
                           action="Finish the workflow/state migration before running render-only mode.")
    proposed, stats = _render_config_candidate(render_config, mapping, workflow, workflow)
    original = render_config.read_bytes()
    print("Mode: render-only (workflow and state files are NOT modified)")
    print(f"Render config: {render_config}")
    if build_path is not None:
        print(f"Validated renamed workflow (read-only): {build_path}")
    else:
        print("NOTE: No --build supplied; producer existence and direct REQUIRES dependencies cannot be checked.")
    print(f"  manifest.step references: {stats['step']}")
    print(f"  manifest.sources producers: {stats['sources']}")
    print(f"  Total render YAML identifier edits: {sum(stats.values())}")
    if proposed == original:
        print("NO CHANGES: Render manifest has no references matching the rename mapping.")
        return
    if dry_run:
        print("DRY RUN: original and proposed render YAML validated; no originals modified or backups created.")
        return

    original_hash = hashlib.sha256(original).hexdigest()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_dir = render_config.parent / f".{render_config.stem}.rename_build_steps.{stamp}.backup"
    backup = backup_dir / render_config.name
    try:
        backup_dir.mkdir(mode=0o700, exist_ok=False)
        if _checksum(render_config) != original_hash:
            raise ValueError("Render YAML changed during preflight")
        shutil.copy2(render_config, backup)
        if _checksum(backup) != original_hash:
            raise ValueError("Backup checksum does not match the original")
        (backup_dir / "manifest.json").write_text(json.dumps({
            "mode": "render-only", "mapping": str(mapping_path),
            "build_read_only": str(build_path) if build_path else None,
            "backups": {str(render_config): str(backup)},
        }, indent=2), encoding="utf-8")
    except Exception as exc:
        raise _failure("BACKUP_FAILED", f"Could not create verified render backup: {backup_dir}",
                       context=f"Cause: {exc}",
                       action="Check permissions and disk space. Render YAML was not modified.") from exc
    try:
        if _checksum(render_config) != original_hash:
            raise ValueError("Render YAML changed after backup; stop other writers")
        _atomic_bytes(render_config, proposed)
        _validate_committed_render(render_config, proposed)
        # Re-check that the committed file still satisfies producer dependencies.
        _render_config_candidate(render_config, {}, workflow, workflow)
        print(f"SUCCESS: Render configuration migrated. Verified backup: {backup}")
    except Exception as exc:
        try:
            _atomic_bytes(render_config, backup.read_bytes(), metadata_source=backup)
            if _checksum(render_config) != original_hash:
                raise ValueError("Restore checksum mismatch")
            source_stat, restored_stat = backup.stat(), render_config.stat()
            if (source_stat.st_mtime_ns != restored_stat.st_mtime_ns or
                    stat.S_IMODE(source_stat.st_mode) != stat.S_IMODE(restored_stat.st_mode)):
                raise ValueError("Restore timestamp or permissions mismatch")
        except Exception as restore_exc:
            raise _failure("ROLLBACK_INCOMPLETE", "Render-only migration and restoration failed.",
                           context=f"Cause: {exc}\nRestore error: {restore_exc}\nBackup: {backup}",
                           action="Do not run LandWeaver; restore the render YAML from the backup using cp -p.") from exc
        raise _failure("MIGRATION_ROLLED_BACK", "Render-only migration failed; original file restored.",
                       context=f"Cause: {exc}\nBackup: {backup}",
                       action="Resolve the error and retry --dry-run.") from exc


def migrate(build_path: Path, mapping_path: Path, *, dry_run: bool = False,
            render_config: Path | None = None) -> None:
    """Validate, back up, migrate, and verify a LiteBuild build and its states.

    Args:
        build_path: LiteBuild YAML configuration path.
        mapping_path: YAML mapping of old PascalCase names to new names.
        dry_run: Validate and preview without changing any original files.
        render_config: Optional LandWeaver render YAML with manifest step references.

    Raises:
        MigrationError: If the migration cannot be completed safely.
    """
    try:
        build_path = build_path.expanduser().resolve(strict=True)
        mapping_path = mapping_path.expanduser().resolve(strict=True)
    except OSError as exc:
        raise _failure(
            "INPUT_MISSING", f"Cannot locate the build or mapping file: {exc}",
            action="Check --build and --mapping paths; both files must already exist.",
        ) from exc
    if render_config is not None:
        try:
            render_config = render_config.expanduser().resolve(strict=True)
        except OSError as exc:
            raise _failure(
                "RENDER_MISSING", f"Cannot locate --render-config: {render_config}",
                context=f"Cause: {exc}",
                action="Supply an existing render YAML path; no files were modified.",
            ) from exc
        if render_config in (build_path, mapping_path):
            raise _failure(
                "RENDER_PATH_COLLISION", "--render-config must differ from --build and --mapping.",
                context=f"Render config: {render_config}",
                action="Pass the separate LandWeaver render.yml file.",
            )
    mapping = _mapping(mapping_path)
    try:
        original_config = _validated_config(build_path)
    except Exception as exc:
        raise _failure(
            "WORKFLOW_INVALID", f"Original workflow failed Cerberus validation: {build_path}",
            context=f"Validator diagnostic: {exc}",
            action="Fix the original workflow before renaming. No files were modified.",
        ) from exc
    try:
        with build_path.open(encoding="utf-8") as stream:
            raw = _yaml().load(stream)
    except Exception as exc:
        raise _failure(
            "WORKFLOW_READ", f"Cannot parse original workflow YAML: {build_path}",
            context=f"Cause: {exc}", action="Correct the YAML and retry --dry-run.",
        ) from exc
    if not isinstance(raw, dict):
        raise _failure("WORKFLOW_FORMAT", f"Workflow YAML is not a mapping: {build_path}",
                       action="Provide a valid LiteBuild WORKFLOW mapping.")
    workflow_stats = _workflow_rename_stats(raw, mapping)
    original_text = build_path.read_bytes().decode("utf-8")
    proposed_yaml = _rewrite_identifier_text(original_text, raw, mapping)
    original_workflow = copy.deepcopy(raw[STEP_SECTION])
    before = _canonical(raw)
    _renamed_workflow(raw, mapping)
    _validate_only_identifier_changes(before, raw, mapping)
    if _canonical(raw) == before:
        raise _failure("WORKFLOW_NOCHANGE", "The mapping did not change any workflow identifiers.",
                       context=f"Workflow: {build_path}",
                       action="Check the mapping entries and source workflow.")
    # Verify that the source-level edits produce exactly the intended YAML data.
    # In particular, COMMAND values must remain character-for-character equal.
    try:
        proposed_data = _canonical(_yaml().load(proposed_yaml.decode("utf-8")))
    except Exception as exc:
        raise _failure("WORKFLOW_REWRITE", "Renamed YAML cannot be parsed.",
                       context=f"Workflow: {build_path}\nCause: {exc}",
                       action="Inspect identifier formatting; no files were modified.") from exc
    if proposed_data != _canonical(raw):
        raise _failure(
            "WORKFLOW_PRESERVATION", "Text edits did not produce the expected workflow.",
            context=f"First difference: {_first_difference(_canonical(raw), proposed_data)}",
            action="Do not run the migration; check the reported field and source line.",
        )
    try:
        _validate_proposed_workflow(build_path, proposed_yaml)
    except Exception as exc:
        raise _failure(
            "WORKFLOW_PROPOSED_INVALID", "Renamed workflow failed Cerberus validation.",
            context=f"Workflow: {build_path}\nValidator diagnostic: {exc}",
            action="Ensure LiteBuild's installed schema supports Group-Name, and inspect references.",
        ) from exc

    BuildStateManager, StateFileStatus, get_state_file = _state_tools()
    profile_names = _profile_names(original_config)
    default_path = get_state_file(build_path, "")
    if default_path.is_file():
        profile_names.append("")
    if not profile_names:
        raise _failure(
            "STATE_COVERAGE", "No profiles or default state found; cannot establish state coverage.",
            context=f"Workflow: {build_path}",
            action="Confirm this build has existing completed state before migrating.",
        )
    state_changes: dict[Path, tuple[dict, dict, bytes]] = {}
    for profile in profile_names:
        display = profile or "_default"
        path = get_state_file(build_path, profile)
        if not path.is_file():
            raise _failure(
                "STATE_MISSING", f"Missing state for profile {display}: {path}",
                context="A configured profile has no existing state file.",
                action="Confirm the profile was previously built and the config path has not changed. "
                       "Do not run a rebuild to fix this; inspect the expected state directory.",
            )
        manager = BuildStateManager(path)
        try:
            manager.load_state()
            if manager.status is not StateFileStatus.CURRENT:
                raise ValueError(f"State status is {manager.status!r}, expected CURRENT")
            original_bytes = path.read_bytes()
            old_state = json.loads(original_bytes)
        except Exception as exc:
            raise _failure(
                "STATE_INVALID", f"Invalid or obsolete state for profile {display}: {path}",
                context=f"Cause: {exc}",
                action="Inspect the state file without overwriting it; correct the issue or restore a valid backup.",
            ) from exc
        old_steps = old_state["steps"]
        conflicts = sorted(set(mapping.values()) & set(old_steps))
        if conflicts:
            details = ", ".join(
                f"{old} -> {new}" for old, new in mapping.items() if new in conflicts
            )
            raise _failure(
                "STATE_COLLISION", f"State-key collision for profile {display}: {', '.join(conflicts)}",
                context=f"State file: {path}\nConflicting renames: {details}",
                action="Inspect the destination state records. Do not overwrite them; resolve "
                       "whether this profile has already been migrated.",
            )
        present = sorted(set(mapping) & set(old_steps))
        if not present:
            raise _failure(
                "STATE_COVERAGE", f"No mapped old step keys found for profile {display}.",
                context=f"State file: {path}\nExpected at least one: {', '.join(mapping)}",
                action="Confirm this is the correct state file and profile. Its step records may "
                       "be incomplete or already migrated; migration cannot assume either.",
            )
        new_steps = {mapping.get(key, key): record for key, record in old_steps.items()}
        if len(new_steps) != len(old_steps):
            raise _failure(
                "STATE_COLLISION", f"State-key collision for profile {display}: {path}",
                action="Review the mapped keys and existing state keys before retrying.",
            )
        new_state = {**old_state, "steps": new_steps}
        try:
            manager._validate_state(new_state)
        except Exception as exc:
            raise _failure(
                "STATE_PROPOSED_INVALID", f"Proposed state is invalid for profile {display}: {path}",
                context=f"Cause: {exc}", action="Review the step rename mapping and existing state record structure.",
            ) from exc
        for key, record in old_steps.items():
            new_key = mapping.get(key, key)
            if new_steps[new_key] != record:
                raise _failure(
                    "STATE_PRESERVATION", f"State record changed for profile {display}: {key} -> {new_key}",
                    context=f"State file: {path}\n"
                            f"First difference: {_first_difference(record, new_steps[new_key], 'steps/' + new_key)}",
                    action="Do not migrate; state record contents must remain identical.",
                )
        encoded = (json.dumps(new_state, indent=2, ensure_ascii=False) + "\n").encode()
        state_changes[path] = (old_state, new_state, encoded)

    render_changes: tuple[bytes, dict[str, int]] | None = None
    if render_config is not None:
        render_changes = _render_config_candidate(
            render_config, mapping, original_workflow, raw[STEP_SECTION])

    paths = [build_path, *state_changes]
    if render_config is not None:
        paths.append(render_config)
    # Detect concurrent/external edits between preflight, backup, and commit.
    original_hashes = {path: _checksum(path) for path in paths}
    print(f"Workflow: {build_path}\nProfiles: {len(profile_names)}; state files: {len(state_changes)}")
    for old, new in mapping.items():
        print(f"  {old} -> {new}")
    print("Workflow YAML changes:")
    print(f"  Step definitions: {workflow_stats['step_definitions']}")
    print(f"  REQUIRES references: {workflow_stats['dependencies']}")
    print(f"  TARGET_STEP references: {workflow_stats['targets']}")
    print(f"  Global PARAMETERS keys: {workflow_stats['global_parameters']}")
    print(f"  Profile PARAMETERS keys: {workflow_stats['profile_parameters']}")
    print(f"  Step PARAMETERS keys: {workflow_stats['step_parameters']}")
    print(f"  Total YAML identifier edits: {sum(workflow_stats.values())}")
    if render_config is not None and render_changes is not None:
        _, render_stats = render_changes
        print(f"Render config: {render_config}")
        print(f"  manifest.step references: {render_stats['step']}")
        print(f"  manifest.sources producers: {render_stats['sources']}")
        print(f"  Total render YAML identifier edits: {sum(render_stats.values())}")
    print("State file changes:")
    for path, (old_state, _, _) in state_changes.items():
        num = sum(key in old_state["steps"] for key in mapping)
        print(f"  State {path.name}: {num} keys renamed")
    if dry_run:
        print("DRY RUN: original and proposed workflows Cerberus-validated; "
              "all profile states checked; "
              + ("render manifest validated; " if render_config is not None else "")
              + "no originals modified or backups created.")
        return

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_dir = build_path.parent / f".{build_path.stem}.rename_build_steps.{stamp}.backup"
    try:
        backup_dir.mkdir(mode=0o700, parents=False, exist_ok=False)
    except OSError as exc:
        raise _failure("BACKUP_DIRECTORY", f"Cannot create backup directory: {backup_dir}",
                       context=f"Cause: {exc}",
                       action="Check permissions and available disk space; no originals were modified.") from exc
    originals: dict[Path, Path] = {}
    try:
        for index, path in enumerate(paths):
            if _checksum(path) != original_hashes[path]:
                raise _failure("INPUT_CHANGED", f"Source changed during preflight: {path}",
                               action="Stop other writers and rerun --dry-run before migrating.")
            backup = backup_dir / f"{index:03d}_{path.name}"
            shutil.copy2(path, backup)
            if _checksum(path) != _checksum(backup):
                raise _failure("BACKUP_VERIFICATION", f"Backup verification failed for: {path}",
                               context=f"Backup: {backup}",
                               action="Check filesystem and disk health. No originals were modified.")
            originals[path] = backup
        manifest = {"build": str(build_path), "mapping": str(mapping_path),
                    "render_config": str(render_config) if render_config else None,
                    "backups": {str(p): str(b) for p, b in originals.items()}}
        (backup_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    except Exception as exc:
        raise _failure(
            "BACKUP_FAILED", "Mandatory backup preparation failed; originals were not modified.",
            context=f"Backup directory: {backup_dir}\nCause: {exc}",
            action="Resolve the backup failure and retry. Partial backup files may be discarded.",
        ) from exc

    try:
        for path in paths:
            if _checksum(path) != original_hashes[path]:
                raise _failure("INPUT_CHANGED", f"Source changed before commit: {path}",
                               action="Stop other writers and rerun --dry-run.")
        _atomic_bytes(build_path, proposed_yaml)
        _validated_config(build_path)
        if render_config is not None and render_changes is not None:
            _atomic_bytes(render_config, render_changes[0])
            _validate_committed_render(render_config, render_changes[0])
        for path, (_, _, payload) in state_changes.items():
            _atomic_bytes(path, payload)
        for path, (_, expected, _) in state_changes.items():
            try:
                manager = BuildStateManager(path)
                manager.load_state()
                if manager.status is not StateFileStatus.CURRENT:
                    raise ValueError(f"State status after commit: {manager.status!r}")
                actual = json.loads(path.read_text(encoding="utf-8"))
            except Exception as verify_exc:
                raise _failure(
                    "STATE_POSTWRITE", f"Committed state file failed validation: {path}",
                    context=f"Cause: {verify_exc}",
                    action="The utility will attempt to restore the verified backups.",
                ) from verify_exc
            if actual != expected:
                difference = _first_difference(expected, actual, "state")
                raise _failure(
                    "STATE_POSTWRITE", f"State verification mismatch: {path}",
                    context=f"First difference: {difference}",
                    action="The utility will restore every file from verified backups.",
                )
        print(f"SUCCESS. Verified backups retained at: {backup_dir}")
    except Exception as exc:
        restoration_errors = []
        for path, backup in originals.items():
            try:
                _atomic_bytes(path, backup.read_bytes(), metadata_source=backup)
                if _checksum(path) != _checksum(backup):
                    raise MigrationError("Restored file checksum mismatch")
                original_stat = backup.stat()
                current_stat = path.stat()
                if (current_stat.st_mtime_ns != original_stat.st_mtime_ns or
                        stat.S_IMODE(current_stat.st_mode) != stat.S_IMODE(original_stat.st_mode)):
                    raise MigrationError("Restored file mtime or permission mismatch")
            except Exception as rollback_exc:
                restoration_errors.append(f"{path} (backup: {backup}): {rollback_exc}")
        if restoration_errors:
            raise _failure(
                "ROLLBACK_INCOMPLETE", f"Migration failed: {exc}",
                context="Rollback could not restore all files:\n" + "\n".join(restoration_errors) +
                        f"\nBackup manifest: {backup_dir / 'manifest.json'}",
                action="Do not run LiteBuild. Restore each affected original from the listed backup "
                       "using a metadata-preserving copy (e.g. cp -p) and verify checksums.",
            ) from exc
        raise _failure(
            "MIGRATION_ROLLED_BACK", f"Migration failed; all original bytes, mtimes, and modes restored.",
            context=f"Cause: {exc}\nBackups: {backup_dir}",
            action="Correct the underlying error and run --dry-run before retrying.",
        ) from exc


def main(argv: list[str] | None = None) -> int:
    """Run the safe migration CLI, returning nonzero on any failure."""
    parser = argparse.ArgumentParser(
        description="Safely rename LiteBuild steps, or migrate only a LandWeaver render manifest.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Mapping file format (YAML):
              CreateDEM: Dem-Canonical
              CleanDEM: Dem-Inpaint
              AlignOSM: Hydro-OsmAlign

            Old identifiers must be PascalCase; new identifiers must be
            PascalCase or PascalCase-PascalCase. No chains or duplicates.

            Optional LandWeaver render YAML:
              With --build: migrates workflow, all profile state files, and
              the render manifest together (original behavior).
              Without --build: updates ONLY render.yml after the workflow/state
              migration has already finished; makes a mandatory render backup.
              Supply --build with --render-only if you want to
              validate the already-migrated workflow without modifying it.

            Examples:
              rename_build_steps --mapping renames.yml --render-config render.yml --dry-run
              rename_build_steps --mapping renames.yml --render-config render.yml
              rename_build_steps --mapping renames.yml --build BUILD.yml --render-config render.yml
              rename_build_steps --mapping renames.yml --build BUILD.yml --render-config render.yml --render-only --dry-run

            Full migration discovers all configured profiles, validates original
            and proposed workflows with Cerberus, and requires valid state files.
            Render-only migration does not load, modify, or back up state files.
            With --build --render-only it validates current workflow dependencies.
            Every changed file receives a verified backup before commit.
        """),
    )
    parser.add_argument("--mapping", required=True, type=Path, metavar="FILE",
                        help="YAML with OldStepName: NewStepName pairs (see examples below)")
    parser.add_argument("--build", type=Path, metavar="FILE",
                        help="LiteBuild workflow YAML; omitted for render-only migration")
    parser.add_argument("--render-only", action="store_true",
                        help="Update only --render-config; use optional --build for read-only dependency checks")
    parser.add_argument("--render-config", type=Path, metavar="FILE",
                        help="Optional LandWeaver render.yml; update manifest.step and manifest.sources IDs")
    parser.add_argument("--dry-run", action="store_true", help="Validate and preview; do not modify originals")
    args = parser.parse_args(argv)
    try:
        if args.render_only or args.build is None:
            if args.render_config is None:
                parser.error("render-only mode requires --render-config")
            migrate_render_only(args.render_config, args.mapping,
                                build_path=args.build, dry_run=args.dry_run)
        else:
            migrate(args.build, args.mapping, dry_run=args.dry_run,
                    render_config=args.render_config)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
