# LiteBuild Configuration File

LiteBuild is a lightweight, file-based build system for data-processing pipelines and shell workflows. It constructs a dependency graph from explicit workflow declarations, resolves command templates, and executes only the steps that need rebuilding.

A workflow configuration describes what each step produces, which upstream artifacts it requires, which external files it consumes, and how to construct its command. Profiles allow the same workflow to build different products without changing the workflow definition.

## Configuration file

Configuration filenames must begin with `BUILD_` . The configuration 
must include `config_type: LiteBuild`.

## Configuration Design

There are two main components to a build:

- **Workflow** — Defines the operations, dependencies, and execution order required to build a product.
- **Command** — Defines the command to execute for each workflow step. Commands are constructed using a templating 
system.

Rather than directly embedding filenames, directory paths, and processing parameters in commands, LiteBuild allows 
these values to be defined separately and referenced by name. This separation allows a workflow to remain stable 
while its datasets, filesystem organization, and processing settings change.

The following configuration sections provide values used in command construction:

- **DIR** — Defines reusable directory paths shared across workflow steps.
- **VARS** — Defines reusable project-specific values.
- **PARAMETERS** — Defines processing options that can be adjusted independently of command templates.
- **PROFILES** — Defines build variations. Selecting a profile allows directory definitions, variables, parameters, 
and source files to be customized for a particular build without modifying the workflow.

A command template might look like the following:

```yaml
COMMAND: gdaldem slope {REQUIRES.dem} "{OUTPUT}" {PARAMETERS}
```

Before executing the command, LiteBuild replaces each placeholder with its resolved value:

- `{REQUIRES.dem}` — The output filename of the required dem processing step.
- `{OUTPUT}` — The output filename of the current step.
- `{PARAMETERS}` — The formatted command-line options for the current step.

## How a Command Is Built

Consider a workflow step that generates a slope raster from an elevation raster:

```yaml
DIR:
  BUILD: "build/{BUILD.profile_name}"

PARAMETERS:
  Dem-Slope:
    compute_edges: true

WORKFLOW:
  Dem-Slope:
    REQUIRES:
      dem: Dem
    OUTPUT: "{DIR.BUILD}/{BUILD.profile_name}_slope.tif"
    RULE:
      COMMAND: >
        gdaldem slope
        {REQUIRES.dem}
        "{OUTPUT}"
        {PARAMETERS}
```

When building the `Death_Valley` profile, LiteBuild:

1. Resolves directory definitions and project variables using the active profile.
2. Resolves named dependencies to the output files of their producing steps.
3. Resolves the step's output filename.
4. Merges and formats the applicable command parameters.
5. Substitutes the resolved values into the command template.

The resulting command is:

```bash
gdaldem slope build/Death_Valley/Death_Valley_DEM.tif \
  "build/Death_Valley/Death_Valley_slope.tif" -compute_edges
```

LiteBuild  uses the resolved dependencies, input files, output file, and command to determine whether the step
needs to execute.

Changing a directory definition, selecting a different profile, adjusting a processing parameter, or changing the 
output filename of an upstream step automatically changes the generated command without requiring modifications to 
the command template.

Because steps don't refer to explicit filenames, the workflow can have steps moved or inserted
with only the REQUIRES statements being modified.

The configuration is organized into sections, each with a specific responsibility.

| Section          | Purpose                                                     |
|------------------|-------------------------------------------------------------|
| `PROJECT`        | Project identity and build-level settings                   |
| `DIR`            | Named filesystem directories                                |
| `VARS`           | Project-defined variables                                   |
| `PARAMETERS`     | Default command parameters, keyed by workflow step          |
| `WORKFLOW`       | Steps, commands, dependencies, inputs, and outputs          |
| `PROFILES`       | Profile-specific inputs, variables, and parameter overrides |
| `PROFILE_GROUPS` | Named collections of profiles                               |
| `DOCS`           | Optional pipeline documentation                             |
| `PROVENANCE`     | Source attribution and provenance definitions               |

In addition to the sections in the config file, Litebuild constructs an additional
section, "BUILD".  This automatically provides values such as the current profile name.

Configuration values are referenced through named namespaces using the `{NAMESPACE.name}` syntax. This makes the 
origin and purpose of each reference explicit.

| Reference              | Meaning                                   |
|------------------------|-------------------------------------------|
| `{PROJECT.NAME}`       | Project name                              |
| `{DIR.BUILD}`          | Configured build directory                |
| `{VARS.SRS}`           | Project-defined variable                  |
| `{BUILD.profile_name}` | Active profile name supplied by LiteBuild |


### Naming Rules

- Section and configuration field names use uppercase identifiers.
- Runtime attributes and semantic input and dependency aliases use lowercase `snake_case`.
- Workflow step identifiers are case-sensitive and use `PascalCase`.
- Workflow step identifiers may also consist of two hyphen-separated `PascalCase` components, e.g `Dem-Canonical`.
By convention, the first component identifies the group and the second identifies the operation. Generated workflow 
documentation displays the group separately.

## Configuration Sections

### PROJECT

Defines project identity and build settings:

```yaml
PROJECT:
  NAME: US
  DESCRIPTION: >
    Builds derived datasets from source inputs.
  TARGET_STEP: Export-MBtiles
```

`NAME`, `DESCRIPTION`, and `TARGET_STEP` identify the project and its default target. 
`PROVENANCE_CHECK` controls source attribution validation: `off` (default), `warn`, or `fail`. 
See [Provenance](#provenance).

### DIR

Defines named  directories rather than arbitrary constants or individual file paths. Directory 
definitions may reference other directories, project variables, and runtime values.

```yaml
DIR:
  INPUT: input
  SOURCE: "{DIR.INPUT}/sources"
  CACHE: cache
  BUILD: "build/{BUILD.profile_name}"
  OUT: "{DIR.BUILD}/out"
```

`INPUT` is a reserved directory name with special behavior. LiteBuild uses `DIR.INPUT` as the base directory 
for relative filenames in a profile's `INPUT_FILES` list. Absolute filenames are used as-is. `DIR.INPUT` may be 
an empty string when no common directory prefix is required.

All other directory names are user-defined and may be chosen to suit the project's filesystem organization. 
LiteBuild assigns no special meaning to these names.

Directory values are referenced using `{DIR.NAME}`, such as `{DIR.BUILD}` or `{DIR.CACHE}`.

### VARS

Contains project-specific variables that LiteBuild does not interpret. These may include constants, identifiers, 
or file paths. No particular variable names are required.

```yaml
VARS:
  SEGMENT: uswest
  SRS: EPSG:3857
  MANIFEST: "{DIR.BUILD}/{BUILD.profile_name}_manifest.yml"
  EVT_RECLASSIFY: "{DIR.CONFIG}/landfire_evt_reclassify.yml"
```

Use `{VARS.NAME}` to reference a variable. Profiles can override variables in their own `VARS` section. 
Values can be strings, numbers, booleans, lists of strings, or null. Template references must resolve to scalar 
values; lists cannot be interpolated into strings.

### PARAMETERS

Defines command parameters by the exact workflow step identifier, not a separate rule name.

```yaml
PARAMETERS:
  Dem-Canonical:
    r: cubicspline
    co: COMPRESS=ZSTD
```

Parameters are merged separately for each workflow step. From lowest to highest precedence:

1. Top-level `PARAMETERS`: project-wide defaults.
2. `PROFILES.<profile>.PARAMETERS`: overrides for the selected profile.
3. `WORKFLOW.<step>.PARAMETERS`: step-local overrides.

A higher-precedence value replaces the lower-precedence value for the same parameter; other parameters are retained. Place options that should vary by profile in the top-level defaults rather than in the step-local block. The command-line interface does not provide parameter overrides.

Parameters are command options rather than general-purpose template variables. Use `{PARAMETERS}` in `RULE.COMMAND` to insert the merged, formatted options. If any parameters are defined after merging, the command must include this placeholder. Parameter values may reference qualified scalar configuration variables.

## WORKFLOW

Each key in `WORKFLOW` identifies a step and is the authoritative identifier for dependency references and parameter configuration.

A step declares:

| Field | Purpose |
|---|---|
| `DESCRIPTION` | Optional human-readable description of the step |
| `ENABLED` | Include the step in the dependency graph (default: `true`) |
| `OUTPUT` | Required single primary output file used for incremental builds |
| `REQUIRES` | Mapping of semantic aliases to upstream step identifiers |
| `INPUTS` | Mapping of semantic aliases to external file inputs |
| `PARAMETERS` | Step-local command parameters, when needed |
| `POSITIONAL_FILENAMES` | Optional ordered list of filename templates |
| `RULE` | Required command template and command-formatting directives |

A disabled step cannot be selected as a target or required by an enabled step. Dependency cycles are invalid.

### Named dependencies: REQUIRES

`REQUIRES` declares upstream steps and assigns their outputs semantic names local to the receiving step.

```yaml
WORKFLOW:
  Dem-Slope:
    DESCRIPTION: Calculates slope from the cleaned elevation raster.
    REQUIRES:
      dem_clean: Dem-Clean
    OUTPUT: "{DIR.BUILD}/{BUILD.profile_name}_slope.tif"
    RULE:
      COMMAND: >
        gdaldem slope {REQUIRES.dem_clean} "{OUTPUT}"
```

`{REQUIRES.dem_clean}` resolves to the output path of `Dem-Clean`. It does not expand to the producer's name.

Choose aliases that describe the artifact required by the receiving command, including any properties or guarantees necessary for its correct operation. For example, `dem_clean` and `dem_canonical` express different requirements. An alias is not merely an abbreviation of the producer step name.

All declared requirements participate in the dependency graph and file freshness checks, even when they are not referenced in the command. This supports execution-only dependencies, such as a step that prepares directories and produces a marker file.

### Named external inputs: INPUTS

`INPUTS` declares external files consumed by a step. These files are tracked for existence, freshness, and provenance. Use `{INPUTS.name}` to reference an external input in a command.

```yaml
WORKFLOW:
  Env-PrecipAlign:
    DESCRIPTION: Aligns precipitation data to the canonical elevation grid.
    REQUIRES:
      dem_canonical: Dem-Canonical
    INPUTS:
      precip_source: "{DIR.SOURCE}/US_raw_precip.tif"
    OUTPUT: "{DIR.BUILD}/{BUILD.profile_name}_precip.tif"
    RULE:
      COMMAND: >
        geo-raster align {INPUTS.precip_source}
        {REQUIRES.dem_canonical} "{OUTPUT}" {PARAMETERS}
```

The command is illustrative; substitute the actual utility and options required by your workflow.

Required outputs are implicit file dependencies. Do not repeat them in `INPUTS`. A step with no external inputs can omit `INPUTS`.

### REQUIRES versus INPUTS

|                                              | `REQUIRES`               | `INPUTS`                              |
|----------------------------------------------|--------------------------|---------------------------------------|
| Configuration value                          | Upstream step identifier | External file path or file collection |
| Command reference                            | `{REQUIRES.alias}`       | `{INPUTS.alias}`                      |
| Creates a DAG edge                           | Yes                      | No                                    |
| Participates in file freshness checks        | Yes                      | Yes                                   |
| Required to appear explicitly in the command | No                       | No                                    |

Declaration order does not determine the meaning or argument order of named references in a command. The command template explicitly selects its arguments. Reordering or adding a dependency must not change which artifacts existing references resolve to.

Use named references with the exact namespace and alias. Indexed references and dependency lists are not supported.

## Command templates and rules

`RULE.COMMAND` defines the shell command. Use YAML folded blocks (`>`) for readability or literal blocks (`|`) for multi-command scripts.

| Placeholder                       | Meaning                                         |
|-----------------------------------|-------------------------------------------------|
| `{REQUIRES.alias}`                | Resolved output of a named upstream requirement |
| `{INPUTS.alias}`                  | Resolved named external input                   |
| `{OUTPUT}`                        | Current step's resolved output path             |
| `{PARAMETERS}`                    | Formatted command parameters                    |
| `{DIR.NAME}`, `{VARS.NAME}`, etc. | Qualified configuration or runtime values       |

Every command must include `{OUTPUT}`. When parameters  are configured, their corresponding placeholders are 
also required.

### **Shell quoting**

Shell quoting ensures that filenames and other arguments containing spaces or special characters are passed to 
the command as a single argument rather than being split or interpreted by the shell. LiteBuild automatically 
quotes resolved file references where appropriate, while leaving general-purpose namespace values unquoted to 
preserve flexibility in command construction.

The command expansion policy is:

| Reference                     | Formatting                     |
|-------------------------------|--------------------------------|
| `{OUTPUT}`                    | Automatically shell-quoted     |
| `{INPUTS.alias}` — scalar     | Automatically shell-quoted     |
| `{REQUIRES.alias}`            | Automatically shell-quoted     |
| `{INPUTS.alias}` — collection | Existing collection formatting |
| `{PARAMETERS}`                | Existing parameter formatting  |
| `{DIR.name}`                  | Raw text                       |
| `{VARS.name}`                 | Raw text                       |
| `{BUILD.profile_name}`        | Raw text                       |
| `{PROJECT.name}`              | Raw text                       |

Do not add quotes around automatically quoted references. Raw text references must be explicitly quoted in the 
command template when necessary.

### Rule options

| Option                 | Default      | Purpose                                                                                  |
|------------------------|--------------|------------------------------------------------------------------------------------------|
| `COMMAND`              | Required     | Shell command template                                                                   |
| `DASH`                 | `-`          | Parameter flag prefix                                                                    |
| `UNQUOTED_PARAMS`      | `[]`         | Parameters emitted without shell quoting                                                 |
| `INPUT_STYLE`          | `positional` | Format named file collections as positional arguments or repeated switches               |
| `INPUT_SWITCH_NAME`    | —            | Required for collection formatting with `INPUT_STYLE: switch`                            |
| `INPUT_QUOTED`         | `true`       | Shell-quote individual files in named collections                                        |
| `NO_INPUTS`            | `false`      | Suppress the warning for declared external inputs not referenced directly by the command |

`INPUT_STYLE` and `INPUT_QUOTED` apply to collection-valued inputs, not scalar named references.

### Parameter formatting

`RULE.DASH` selects the prefix used when formatting `{PARAMETERS}`. The default is `-`; use `--` for GNU-style long 
options.

`RULE.UNQUOTED_PARAMS` lists parameter names whose multi-word values must be emitted without enclosing quotes, 
such as GDAL's `te`, `tr`, or `srcwin` arguments.

```yaml
Dem-Preview:
  REQUIRES:
    dem: Dem-Canonical
  OUTPUT: "{DIR.BUILD}/{BUILD.profile_name}_preview.tif"
  PARAMETERS:
    srcwin: "0 0 4000 4000"
  RULE:
    COMMAND: >
      gdal_translate {PARAMETERS} {REQUIRES.dem} "{OUTPUT}"
    UNQUOTED_PARAMS: [srcwin]
```

Parameter formatting follows the value type (assuming `DASH: "--"`):

| YAML parameter         | Generated arguments       |
|------------------------|---------------------------|
| `overwrite: true`      | `--overwrite`             |
| `overwrite: false`     | Omitted                   |
| `threshold: 10`        | `--threshold 10`          |
| `label: "High relief"` | `--label 'High relief'`   |
| `band: [red, green]`   | `--band red --band green` |
| `threshold: null`      | Omitted                   |

A null override removes an inherited option from the generated command. For normal multi-word values, shell quoting 
preserves the value as a single argument. Use `UNQUOTED_PARAMS` only for scalar values intentionally emitted as raw 
shell text; it takes precedence over normal type-specific formatting.

### Multi-command and setup steps

Use `&&` when a later command must execute only after an earlier one succeeds. A setup step may produce a marker file as its primary output.

```yaml
Setup-Dirs:
  OUTPUT: "{DIR.BUILD}/.dirs_setup"
  RULE:
    COMMAND: >
      mkdir -p "{DIR.BUILD}" "{DIR.TEMP}" "{DIR.CACHE}"
      && touch "{OUTPUT}"
    NO_INPUTS: true
```

`NO_INPUTS` suppresses the warning when declared external inputs are not directly referenced in the command. It does not remove dependency tracking.

## PROFILES

Profiles provide different source datasets, project variables, and step parameters for the same workflow. 
Profile-specific file paths can be constructed using `{BUILD.profile_name}`.

The following would allow Tetons and Rainier to be built with the same workflow but with some 
values updated.

```yaml
PROFILES:
  Tetons:
    INPUT_FILES:
      - S1M_n2410w1190_20250718.tif
      - S1M_n2410w1180_20250718.tif
    VARS:
      SEGMENT: tetons
    PARAMETERS:
      Dem-Canonical:
        tr: "1.3 1.3"
  Rainier:
    INPUT_FILES:
    - USGS_13_n47w122_20250813.tif
    PARAMETERS:
      Dem-Canonical:
        te: -13616037 5794108 -13498061 5948006
```

`INPUT_FILES` describes a collection of source files. Relative entries are resolved using `DIR.INPUT`. 
`PARAMETERS` overrides are keyed by workflow step identifier. 
`VARS` overrides project-defined variables.

Profile names must start with a letter or digit and may contain letters, digits, periods, underscores, and 
hyphens. Names starting with an underscore are reserved.

### Profile file collections

Bind the entire `{INPUT_FILES}` collection to a named input using the exact expression as its value:

```yaml
WORKFLOW:
  Dem-Vrt:
    INPUTS:
      dem_tiles: "{INPUT_FILES}"
    OUTPUT: "{DIR.BUILD}/{BUILD.profile_name}.vrt"
    RULE:
      COMMAND: >
        gdalbuildvrt -overwrite "{OUTPUT}" {INPUTS.dem_tiles}
```

For a profile with `DIR.INPUT: input` and files `tile1.tif` and `tile2.tif`, the named reference expands to 
`input/tile1.tif input/tile2.tif`. Each filename is quoted individually if needed. Do not quote the entire 
reference. A profile without `INPUT_FILES` supplies an empty collection.

For utilities requiring repeated options, configure `INPUT_STYLE: switch` and `INPUT_SWITCH_NAME: --input` in `RULE`. 
The same collection then expands to `--input input/tile1.tif --input input/tile2.tif`.

## PROFILE_GROUPS

A profile group allows a collection of profiles to be built.

```yaml
PROFILE_GROUPS:
  WESTERN:
    - Tetons
    - Death_Valley
```

Group members reference existing profile names.

## Incremental builds and provenance

LiteBuild uses the dependency graph to determine execution order. A step is rebuilt when its output is missing, a 
resolved input is newer than its output, its fully expanded command changes relative to saved build state, or an 
upstream dependency is scheduled to rebuild. Template, input-list, and parameter hashes are diagnostic only; the 
expanded command is the command-identity check. An existing output without a saved step record can be adopted if 
its filesystem timestamps are current. A required output is tracked even if another program changes it independently 
of its producing step.

Both external inputs and upstream requirements are tracked without repeating their paths in configuration. Upstream 
outputs are distinguished from external sources when reporting source provenance.

## DOCS

DOCS is an optional section to improve Build reports.
It groups workflow steps by the prefix before the hyphen in their step IDs. Each group can have
an description for what the group as a whole does.
The  declaration order defines the group order in the report.

```yaml
DOCS:
  RENDER_DOC: render.md
  GROUPS:
    Dem:
      DESCRIPTION: Prepare elevation datasets.
    Env:
      DESCRIPTION: Prepare environmental datasets.
```

`RENDER_DOC` is a reference displayed in the report. Each group may have a `DESCRIPTION`. Use the command-line
`--describe` option to generate a workflow report, optionally with `--describe-output` to write it to a file.

## Provenance

`PROVENANCE` attributes external files consumed by the resolved workflow. Files produced by steps in that workflow 
are excluded from the source inventory. Each entry requires exactly one of `INPUT` (source data) or `CONFIG` 
(configuration or supporting assets), plus `DESCRIPTION`. `ATTRIBUTION` and `CITATION` are optional strings.

```yaml
PROVENANCE:
  Elevation:
    INPUT: "{DIR.INPUT}/USGS_*.tif"
    DESCRIPTION: Source elevation tiles.
    ATTRIBUTION: US Geological Survey
  RenderSettings:
    CONFIG: "{DIR.CONFIG}/render.yml"
    DESCRIPTION: Rendering configuration.
```

Selectors support exact paths and Unix-style wildcard patterns. Exact matches take precedence over wildcard matches. Multiple matching exact entries or multiple matching wildcard entries without an exact match are ambiguous.

Set `PROJECT.PROVENANCE_CHECK` to `off` to disable provenance checking, `warn` to report missing or ambiguous attribution, or `fail` to reject incomplete attribution.

## Generated manifest

Enable manifest generation by setting the top-level `VARS.MANIFEST` to a filename template, for example `"{DIR.BUILD}/{BUILD.profile_name}_manifest.yml"`. LiteBuild writes the manifest before build planning and execution, for the resolved target and its dependencies. Unchanged content preserves the manifest modification time.

The generated manifest is a resolved, profile-specific interface for other applications. It is not a copy of the workflow configuration. In particular, the two fields have deliberately different representations in the generated manifest.

| Field | Workflow configuration | Generated manifest |
|---|---|---|
| `INPUTS` | Named external file inputs | Flat list of all resolved input paths, including upstream outputs |
| `REQUIRES` | Alias-to-producer-step mapping | Alias-to-resolved-output-path mapping |

The manifest includes its version, project root, and profile. For each resolved workflow step, `INPUTS` is the complete file dependency inventory, while `REQUIRES` preserves semantic identities for required artifacts.

Example from the Death Valley manifest (excerpt):

```yaml
MANIFEST:
  version: 1
  project_root: /Volumes/Mike EXT/map_rasters/US
  profile: Death_Valley
Env-PrecipAlign:
  INPUTS:
    - input/sources/US_raw_precip.tif
    - build/Death_Valley/Death_Valley_DEM.tif
  REQUIRES:
    dem_canonical: build/Death_Valley/Death_Valley_DEM.tif
```

Manifest contract:

- `INPUTS` is a list of file paths (`list[str]`).
- `REQUIRES` is a mapping of semantic aliases to file paths (`dict[str, str]`).
- Required outputs are included in `INPUTS`, except that the manifest file itself is excluded from its own input inventory.
- Relative paths are resolved against `MANIFEST.project_root`; files outside that root retain absolute paths.
- Empty collections are represented by `INPUTS: []` and `REQUIRES: {}`.
- Consumers resolve dependencies by semantic name, without knowing the upstream producer step.

The duplicated paths are intentional: consumers can iterate the complete input inventory or perform direct semantic lookup without reconstructing the workflow graph.

### Example: LandWeaverServer integration

A LandWeaver configuration declares the consuming step and semantic raster names:

```yaml
manifest:
  step: Render-LandWeaver
  sources:
    - water_depth
    - dem
    - precip
    - slope
    - forest
    - lith
    - hillshade_detail
    - hillshade_broad
    - theme
    - snow_dem
```

The `Render-LandWeaver` step in the generated manifest contains those aliases under `REQUIRES`. LandWeaverServer resolves the raster paths directly by alias, and uses `INPUTS` to validate its configuration and supporting file declarations. Missing aliases or raster files produce validation errors; no producer-name translation or compatibility fallback is used.

This separates the application contract (what resource is needed) from workflow implementation (how that resource is produced).
