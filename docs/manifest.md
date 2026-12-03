# LiteBuild Specification: Profile Build Manifest

Status: Proposed design — no code\
Scope: LiteBuild only\
Companion specification: LandWeaver manifest consumption (separate)

## 1. Overview

LiteBuild will generate a profile-specific build manifest containing the resolved input files and dependency outputs for each workflow step.

The manifest records the resolved file relationships for a profile build. LiteBuild generally passes input filenames explicitly to commands, but some applications consume too many files for a practical command-line interface. The manifest provides those applications with a machine-readable description of their declared inputs and dependency outputs, eliminating the need to reconstruct filenames independently.


### 1.1 Objectives

The manifest will:

1. Make LiteBuild's resolved filenames available to downstream applications.
2. Eliminate duplicate filename definitions between LiteBuild and consumers.
3. Support any number of profiles without additional configuration.
4. Integrate with existing LiteBuild dependency tracking.
5. Avoid unnecessary rebuilds when manifest contents are unchanged.
6. Fail clearly when manifest generation encounters invalid build definitions.

## 2. Manifest structure

### 2.1 Filename

The optional GENERAL.MANIFEST setting specifies the output path for the profile build manifest. LiteBuild resolves the path using its existing 
configuration-variable mechanism. No particular directory variable or filename convention is required. When the setting is absent, manifest 
generation is disabled.

MANIFEST is a reserved configuration variable and can be referenced as {MANIFEST} in workflow INPUTS and RULE.COMMAND templates.

```yaml
GENERAL:
  MANIFEST: "{BUILD_DIR}/{profile_name}_manifest.yml"
```

### 2.2 Schema

The manifest contains one entry per resolved workflow step.

Each entry has two sections:

- `INPUTS`: Resolved file paths declared in the step's `INPUTS`.
- `REQUIRES`: Mapping from direct dependency step name to that step's resolved `OUTPUT`.

Example:

```
LandWeaver:
  INPUTS:
    - config/render.yml
    - config/EVT_theme.qml
    - config/humid_base_color_ramp.txt
    - config/arid_base_color_ramp.txt
    - config/humid_vegetation_color_ramp.txt
    - config/arid_vegetation_color_ramp.txt
    - config/arid_red_base_color_ramp.txt
    - config/snow_color_ramp.txt

  REQUIRES:
    CreateDEM: build/USWest/USWest_DEM.tif
    AlignLith: build/USWest/USWest_lith.tif
    AlignPrecipMask: build/USWest/USWest_precip.tif
    AlignForestMask: build/USWest/USWest_forest.tif
    ReplaceEVTWater: build/USWest/USWest_EVT_water_adjusted.tif
    DynamicHillshade: build/USWest/USWest_hillshade.tif
    BroadHillshade: build/USWest/USWest_hillshade_broad.tif
    CreateEffectiveSnowDEM: build/USWest/USWest_snow_elevation.tif
    RenderLakeDepth: build/USWest/USWest_water_rgba.tif
```

The paths are taken from LiteBuild's resolved configuration. `INPUTS` records the fully resolved input filenames exactly as supplied to the step, including inputs derived from `REQUIRES`. `REQUIRES` independently records the named direct dependency relationships. The same filename may legitimately appear in both sections.

### 2.3 Path conventions

- Paths are normalized relative to the LiteBuild project root when possible.
- Absolute paths are retained for files outside the project root.
- Consumers resolve relative paths against the project root, not against the manifest's containing directory.
- No unresolved placeholders such as `{BUILD_DIR}` or `{profile_name}` may appear.

Because a standalone consumer may not know the project root, the manifest should identify it explicitly, for example:

```
MANIFEST:
  version: 1
  project_root: /path/to/project
  profile: USWest
```

The absolute `project_root` is deliberate, machine-specific metadata: it makes relative path resolution unambiguous for standalone consumers. `MANIFEST` is a reserved top-level metadata key and cannot also be a workflow step name.

## 3. Manifest generation

### 3.1 Generation timing

The manifest must be generated after LiteBuild resolves the profile and workflow, but before executing steps that consume it.

This is necessary because some apps will need the manifest as an input during the same build.

Conceptually:

```
Load configuration
       ↓
Resolve selected profile and workflow
       ↓
Resolve input and output filenames
       ↓
Generate/update profile manifest
       ↓
Determine steps requiring execution
       ↓
Execute build
```

The manifest describes the resolved build configuration, not a record of completed work.

**Planning versus execution:** A normal build creates or updates the manifest before evaluating which steps are up to date. Plan-only and dry-run operations must remain read-only: they determine whether the manifest *would* be created, updated, or left unchanged, and may report that prospective status, but do not write it.

### 3.2 Scope

The manifest will include all resolved workflow steps, not merely the steps selected for execution.

This is important because a dependency can be up to date and still be required by another step.

A step's presence in the manifest does not imply that it executed during the current build.

### 3.3 Deterministic output

Given identical resolved build configuration, LiteBuild must generate identical manifest content.

Requirements:

- Stable ordering of workflow steps.
- Stable ordering of `INPUTS`.
- Stable ordering of `REQUIRES`.
- Consistent path normalization.
- No volatile timestamps or execution durations.
- No machine-dependent metadata beyond explicitly required path resolution.

## 4. Write only when changed

LiteBuild must compare the newly generated manifest against the existing manifest.

| Condition                  | Behavior                                |
|----------------------------|-----------------------------------------|
| Manifest absent            | Create it                               |
| Manifest content changed   | Atomically replace it                   |
| Manifest content unchanged | Leave the file untouched                |
| Generation fails           | Preserve the existing manifest and fail |

The modification time must remain unchanged when the content is unchanged.

This is essential because the manifest will be a tracked input to downstream LiteBuild steps.

An unchanged build configuration must not trigger a LandWeaver rebuild simply because LiteBuild regenerated identical YAML.

### 4.1 Atomic updates

LiteBuild should:

1. Construct the complete manifest.
2. Validate its structure.
3. Serialize it deterministically.
4. Compare it with the existing file.
5. Write to a temporary file only if changed.
6. Atomically replace the destination.

No partially written manifest should ever be visible to downstream steps.

## 5. LiteBuild integration

### 5.1 Declaring the manifest as an input

The consumer explicitly declares its manifest dependency.

Example:

```
LandWeaver:
  DESCRIPTION: >
    Render terrain using raster inputs resolved from the
    LiteBuild profile manifest.

  REQUIRES:
    - CreateDEM
    - AlignLith
    - AlignPrecipMask
    - AlignForestMask
    - ReplaceEVTWater
    - DynamicHillshade
    - BroadHillshade
    - CreateEffectiveSnowDEM
    - RenderLakeDepth

  OUTPUT: "{BUILD_DIR}/{profile_name}_biome.tif"

  INPUTS:
    - "{CONFIG_DIR}/render.yml"
    - "{BUILD_DIR}/{profile_name}_manifest.yml"
    - "{CONFIG_DIR}/EVT_theme.qml"
    - "{CONFIG_DIR}/humid_base_color_ramp.txt"
    - "{CONFIG_DIR}/arid_base_color_ramp.txt"
    - "{CONFIG_DIR}/humid_vegetation_color_ramp.txt"
    - "{CONFIG_DIR}/arid_vegetation_color_ramp.txt"
    - "{CONFIG_DIR}/arid_red_base_color_ramp.txt"
    - "{CONFIG_DIR}/snow_color_ramp.txt"

  RULE:
    COMMAND: >
      land-weaver-cli
      --render "{INPUTS[0]}"
      --manifest "{INPUTS[1]}"
      --region {profile_name}
      --output-suffix "_biome"
      --progress
      --output "{OUTPUT}"
    NO_INPUTS: true
```


### 5.2 Self-reference handling

The manifest itself is a declared input to `LandWeaver`, but must not be serialized into its own `LandWeaver.INPUTS`.

For example, this entry is excluded:

```
- build/USWest/USWest_manifest.yml
```

All other declared inputs remain.

This avoids self-referential manifest content while retaining the dependency in LiteBuild's actual build graph.

### 5.3 Dependency tracking

LiteBuild must treat the manifest as an ordinary tracked file input.

When a dependency's resolved output filename changes:

1. The generated manifest content changes.
2. LiteBuild updates the manifest file.
3. A consuming step such as `LandWeaver` is invalidated.
4. The consuming tool receives the new filename.

No special invalidation rules should be necessary beyond the existing input-file tracking.

**Granularity tradeoff:** The manifest contains every resolved workflow step, not just dependencies of a particular consumer. Consequently, changing an unrelated step can update the manifest and invalidate any step that tracks it as an input. This coarse-grained invalidation is an accepted tradeoff for one generic manifest per profile; the manifest must still be written only when its content changes.

## 6. Validation and diagnostics

Manifest generation should fail fast when:

- A declared `REQUIRES` step cannot be resolved.
- A required step does not have a valid resolved output path.
- An input or output contains an unresolved placeholder.
- Two entries would create conflicting manifest keys.
- The destination manifest cannot be written.

### 6.1 Logging

Manifest generation should use ordinary informational diagnostics.

Example:

```
Profile manifest: build/USWest/USWest_manifest.yml
  Steps: 38
  Status: Created
```

On subsequent unchanged builds:

```
Profile manifest: build/USWest/USWest_manifest.yml
  Steps: 38
  Status: Unchanged
```

A changed manifest should report `Updated`.

These are normal build events, not warnings.

## 7. Error handling and negative tests

The implementation must deliberately test failure paths.

| Scenario                          | Expected behavior                            |
| --------------------------------- | -------------------------------------------- |
| Manifest missing                  | Generate it before execution                 |
| Manifest unchanged                | Preserve modification time                   |
| Step output filename changes      | Update manifest and invalidate consumer      |
| Dependency is up to date          | Include it normally                          |
| Required step name invalid        | Fail with actionable diagnostic              |
| Unresolved filename placeholder   | Fail                                         |
| Manifest directory unwritable     | Fail without damaging previous manifest      |
| Partial write failure             | Preserve previous complete manifest          |
| Manifest listed in its own inputs | Exclude only that entry from serialization   |
| No steps need rebuilding          | Manifest unchanged; build remains up to date |
| Plan-only/dry-run with missing manifest | Report prospective creation; do not write files |
| Plan-only/dry-run with changed manifest | Report prospective update; preserve existing file and mtime |
| Dependency output appears in both `INPUTS` and `REQUIRES` | Preserve both representations |
| Unrelated step output changes | Update full manifest; tracked consumers may rebuild |

## 8. Non-goals

This change will not:

- Change the meaning of `REQUIRES`, `INPUTS`, or `OUTPUT`.
- Introduce optional workflow steps.
- Record build execution history or step success status.
- Embed file metadata, hashes, or content checksums.
- Automatically discover undeclared file dependencies.

The manifest records resolved file relationships, not complete data provenance or execution history.

## 9. Implementation sequence

| Step | Implementation                                                          | Validation                                    |
| ---- | ----------------------------------------------------------------------- | --------------------------------------------- |
| 1    | Define manifest schema and serialization                                | Deterministic YAML output                     |
| 2    | Extract resolved `INPUTS` and `REQUIRES` from LiteBuild's existing plan | Correct filenames for multiple profiles       |
| 3    | Implement atomic write-if-changed                                       | Unchanged mtime                               |
| 4    | Integrate generation before execution and up-to-date evaluation         | No false invalidation; read-only plan/dry-run |
| 5    | Add self-reference exclusion                                            | Manifest remains stable                       |
| 6    | Add diagnostics and negative-path tests                                 | Actionable failures                           |
| 7    | Run tick/tock using USWest and Yellowstone                              | Correct output paths; second build up to date |

## 10. Component Reuse

Review existing file-resolution and reporting functions in `build_planner` and `build_reporter` before implementing manifest generation. Reuse existing resolved build-plan data rather than introducing a second filename-resolution mechanism. The manifest must describe the paths LiteBuild actually resolved, not independently reinterpret the workflow YAML.

## 11. Acceptance criteria

The LiteBuild implementation is complete when:

1. Every selected profile automatically receives a generated manifest.
2. The manifest contains resolved inputs and direct dependency outputs for its workflow steps.
3. The manifest can be declared in application INPUTS.
4. An unchanged build does not rewrite the manifest.
5. Changing a dependency's `OUTPUT` definition updates the manifest and invalidates the consumer.
6. Manifest generation failures do not corrupt previously generated manifests.
7. Plan-only and dry-run operations report prospective manifest changes without modifying files.
8. Inputs derived from dependency outputs are preserved in both `INPUTS` and `REQUIRES` where applicable.
9. Manifest generation reuses LiteBuild’s resolved-plan data and does not implement a parallel filename resolver.
