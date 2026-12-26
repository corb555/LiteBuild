# LiteBuild YAML configuration design

**Proposed design · Phase 1**

## Decision

Keep each `BUILD_xx.yml` as the sole build entry point. Move profiles, dataset provenance and workflow documentation into independently editable documents. LiteBuild owns discovery, validation and interpretation. Applications use public LiteBuild queries for all configuration semantics.

A project can adopt a workflow improvement from another project while retaining its own area definitions, citations and workflow descriptions. Each project remains independently usable.

## Document ownership

| Document | Sections | Typical reason to edit |
|---|---|---|
| Primary build | PROJECT, DIR, VARS, PARAMETERS, WORKFLOW | Add a command or change dependencies |
| LiteBuildProfiles | PROFILES, PROFILE_GROUPS | Add an area or override a parameter |
| LiteBuildProvenance | PROVENANCE | Update a dataset source or citation |
| LiteBuildDocs | DOCS.GROUPS | Explain a workflow group |

Keep the existing primary config type. Register each external type with its own schema. Preserve section names, nesting and existing value semantics.

### Primary build excerpt

```yaml
PROJECT:
  PROFILES: profiles.yml
  PROVENANCE: sources/provenance.yml
  DOCS: docs.yml
```

Each reference is optional and accepts one nonempty literal file path. Resolve relative references against the primary file’s directory. Preserve the authored paths on save. Filenames and directory layout are project choices. Multiple builds may explicitly reference the same document.

There is no implicit search, recursive inclusion, inheritance or merge order. The proposed cutover rejects the four former top-level sections in primary files with a migration message.

### Profiles

```yaml
config_type: LiteBuildProfiles
PROFILE_GROUPS:
  uswest:
    - uswest_peaks
    - uswest_shore
PROFILES:
  uswest_peaks:
    VARS:
      SEGMENT: uswest
      CATEGORY: peaks
    PARAMETERS:
      Enrich-Prominence:
        touch-only: false
  uswest_shore:
    VARS:
      SEGMENT: uswest
      CATEGORY: shore
```

Keep group membership and ordering with the profiles. Apply overrides using the existing LiteBuild rules. An explicitly requested but unavailable profile or group is an error.

### Provenance

```yaml
config_type: LiteBuildProvenance
PROVENANCE:
  physiographic_divisions:
    INPUT: "{DIR.SHAPEFILES}/physio.shp"
    DESCRIPTION: USGS physiographic divisions of the conterminous United States.
    CITATION: "Fenneman and Johnson, 1946. https://doi.org/10.5066/P9B1S3K8"
```

Resolve expressions in the original build context. Moving this file into a subdirectory must leave the dataset path unchanged. A provenance entry alone never creates a target dependency.

### Documentation

```yaml
config_type: LiteBuildDocs
DOCS:
  GROUPS:
    Setup:
      DESCRIPTION: >
        Creates the working directories for each profile.
```

Use existing workflow group identifiers. The primary workflow determines execution order and membership.

## Public discovery API

Proposed Python interface exposed by LiteBuild.

```python
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class ConfigPaths:
    """Absolute paths declared by one LiteBuild entry point."""

    build: Path
    profiles: Path | None
    provenance: Path | None
    docs: Path | None

def get_config_paths(build_path: str | Path) -> ConfigPaths:
    """Return declared document paths without opening external files."""
    ...
```

LiteBuild reads the primary document, checks its type and reference syntax, and resolves paths. Discovery requires no selected profile, variable expansion, external file access or execution plan.

| Situation | Query result |
|---|---|
| Reference omitted | None |
| Valid path, including a missing file | Absolute Path |
| Empty, null, malformed or templated reference | Configuration error identifying the primary field |
| Unreadable or invalid primary YAML | Source-specific error |

A declared missing file retains its identity so an editor can show the path that needs repair. LiteBuild reports the missing file when a consumer requests its contents or runs full validation. Applications must never infer filenames, inspect PROJECT keys or implement their own path resolution.

## Loading and validation

Use one reference resolver for discovery and loading. Keep each source document separate from the assembled configuration. Retain source locations through assembly so that errors point to the document the user can edit.

| Operation | Documents read |
|---|---|
| Discover paths | Primary only |
| List profiles or plan a build | Primary and declared profiles |
| Execute | Same inputs as planning |
| Generate documentation or provenance reports | Primary and documents required by the report |
| Full validation | Primary and every declared document |

Validate each loaded file against its expected type and schema. Reject duplicate keys. Validate group members within the profiles file. Check overrides, workflow group references and provenance expressions in build context. For shared documents, distinguish unused entries from invalid references in entries consumed by the build. Report unused entries separately during review.

Show the offending filename, YAML path, line where available and corrective action. For external file failures include the primary reference. Never silently substitute an empty document.

Editing documentation or citations must leave target freshness unchanged. Keep metadata references and contents out of execution fingerprints. Preserve existing freshness behavior for effective build inputs and profile overrides. Test for any existing whole-file timestamp checks that would invalidate outputs after metadata-only changes.

## LandWeaver integration

Phase 1 retains the primary build editor. Verify that opening and saving the primary document preserves all references and leaves external files untouched. Profile selection for execution continues through LiteBuild. Removing inline editing must leave profile selection functional.

Future Profiles, Provenance and Documentation tabs obtain paths through `get_config_paths()`. Editors operate on individual source documents through the registered editing and validation facilities. The assembled execution configuration must never be serialized back into a source file.

## Migration and acceptance

1. Capture resolved commands, target dependencies, output paths and profile group expansion for representative vector and raster builds.
2. Move the four sections into three typed documents, preserving comments, order and formatting. Add references under PROJECT. Update the loader and configurations together.
3. Compare the migrated plans with the baseline for default builds, named profiles and groups. Compare generated documentation and citations.
4. Run discovery from a different working directory. Test omitted, missing, malformed and wrong-type documents, duplicate keys and invalid overrides.
5. Verify that broken documentation fails full validation while a valid build still runs. Verify that a citation edit schedules no work and a changed profile override reaches the intended command.
6. Round-trip a primary file through LandWeaver and confirm external files remain byte-for-byte unchanged.

Dedicated editing tabs, cross-project synchronization and changes to scheduling or rendering are outside Phase 1.
