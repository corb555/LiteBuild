# validate_environment — Design specification

**Status:** Proposed design for review  
**Revision:** 2026-12-10

## 1. Purpose

Prevent a build or render from starting when its execution environment cannot satisfy the declared software requirements. Report all ordinary dependency failures together, with actionable diagnostics, and record actual versions for reproducibility.

The primary use cases are:

- **LandWeaver:** A user installs LandWeaver, configures a project and requests their first render. The application automatically checks the environment that will execute the render, before expensive preparation or rendering begins.
- **LiteBuild:** Before executing a selected build plan, validate the requirements of the commands in that plan. Missing dependencies must be discovered before any build steps execute, not halfway through a long build.

A secondary use case is generating a human-readable environment report and machine-readable version manifest, including supported commands and installation tiers where explicitly defined.

## 2. Architectural constraints

- The validator is a standalone Python tool and library. It must not import GeoFramework, LandWeaver, LiteBuild, GeoRasterTools or GeoVectorTools.
- The validator does not understand application workflow formats. The calling application selects the commands and requirements to validate.
- Each command has one authoritative, unconditional dependency set. All declared dependencies of that command are required, irrespective of its arguments. No conditional requirements, parameter inspection or alternate dependency sets.
- Explicit requirements are authoritative. Never guess, silently override, merge conflicting definitions, weaken constraints or substitute another dependency. Missing required declarations are errors.
- Do not install, upgrade, repair or otherwise modify the environment. Report what the user needs to resolve.
- Foundational validator dependencies are a strict YAML parser and PEP 440 version handling; no GIS or GUI libraries are needed by the validator itself.
- Version inventory and readiness assessment use the same probe results as validation. No redundant discovery pass is needed.

## 3. Responsibilities and integration

| Component | Responsibility |
|---|---|
| validate_environment | Strict configuration parsing, dependency probes, requirement evaluation, diagnostics and reporting. |
| GeoRasterTools / GeoVectorTools | Maintain and ship requirements for their public commands. |
| LiteBuild | Resolve its selected execution plan and supply canonical command identifiers and explicitly declared requirements. |
| LandWeaverServer | Supply its render requirements and invoke validation in the rendering environment. |
| LandWeaver client | Present the result, prevent unsuccessful jobs from starting, and make diagnostics accessible. |

### 3.1 LandWeaver first render

1. User installs the product and starts a render.
2. The application submits the request to the actual execution environment.
3. A lightweight preflight path loads the shipped requirements and validates them before importing processing modules or preparing resources wherever possible.
4. If all requirements succeed, rendering proceeds automatically. The results are retained for the render report.
5. If any requirement fails, rendering does not start. The client presents all failures in one report, including installed/required versions, the reason for each failure and a project URL where supplied.
6. After correcting the environment, the user retries the render; the checks run again.

Validation must run on the server for remote rendering. A client-side check is not evidence of server readiness. If the server cannot start because its bootstrap dependencies are missing, the client must show that startup failure separately. Preflight cannot diagnose failures that prevent the preflight itself from running.

### 3.2 LiteBuild

LiteBuild determines the commands in its selected execution plan and supplies their identifiers to the validator. A shared dependency is probed once and evaluated against all relevant constraints. If any required dependency is unsatisfied, no processing steps start.

Use the actual commands in the selected plan, not every command shipped by every installed package. The command mapping must be explicit and deterministic. Arbitrary shell constructs, dynamically generated command names and commands without a declaration cannot be treated as validated by guessing. LiteBuild must provide an explicit requirement mapping or reject the unvalidated plan. The exact mechanism for mapping existing RULE.COMMAND strings requires a separate LiteBuild integration design; do not modify its command syntax as part of the standalone validator implementation.

### 3.3 Validation timing

Run before every build/render request; no persistent success cache in the initial implementation. Within one invocation, deduplicate probes. Measure preflight latency before considering any caching policy, particularly for preview jobs.

## 4. Configuration model

YAML configuration comprises independently owned sections. A section may be supplied in one combined file or in separate files, but each section may appear at most once across an invocation. Duplicate YAML keys, unknown fields and duplicate definitions are fatal. Files are not an override stack.

| Section | Purpose | Required when |
|---|---|---|
| `tools` | Named dependency discovery definitions | All modes |
| `commands` | Canonical command identifiers mapped to unconditional version requirements | Command validation or command assessment |
| `requires` | Direct project dependency constraints | If direct requirements are used |
| `tiers` | Explicit named groups of commands and direct requirements | Optional assessment only |

The calling application may supply the selected command identifiers directly rather than writing a temporary YAML file. An explicit selection must exist in validation mode (direct requirements, selected commands, or both); an accidentally empty selection must not be reported as a successful project validation. Commands that genuinely have no requirements may be explicitly declared with an empty mapping.

The following configuration is illustrative. Version ranges are examples, not established minimum supported versions for GeoSuite.

```yaml
tools:
  gdal_translate:
    command: gdal_translate
    version_argument: --version
    match_pattern: 'GDAL\s+(?P<version>[0-9]+(?:\.[0-9]+)+)'
    url: https://gdal.org/
  numpy:
    module: numpy
    distribution: numpy
    url: https://numpy.org/
  rasterio:
    module: rasterio
    distribution: rasterio
    url: https://rasterio.readthedocs.io/
  scipy:
    module: scipy
    distribution: scipy
    url: https://scipy.org/

commands:
  geo-raster.category_fill:
    numpy: '>=1.24'
    rasterio: '>=1.3'
  geo-raster.broad_hillshade:
    numpy: '>=1.24'
    rasterio: '>=1.3'
    scipy: '>=1.10'

requires:
  gdal_translate: '>=3.8,<4'
```

Each tool definition has exactly one discovery mechanism. Executable definitions require `command`, `version_argument` and `match_pattern`; Python distribution definitions require `module` and `distribution`. Optional `url` is an informational project link, never fetched or executed by the validator. Mixing discovery mechanisms in one definition is invalid.

Every dependency reference must resolve exactly to a declared tool. Every selected command must resolve exactly to a declared command. Command requirements may overlap; all applicable constraints must be satisfied. Report conflicting or unsatisfied constraints with their originating commands, without silently choosing one constraint over another.

### 4.1 Ownership and composition

Each product maintains its own requirements rather than requiring users to author them. Shared discovery rules can be distributed separately. For the initial implementation a caller supplies a complete, non-conflicting configuration with one section of each applicable type. Combining command catalogs from independently installed products into a single invocation needs an explicit composition interface: reject duplicate names, never override, and preserve provenance. Do not introduce an implicit search path, automatic registry discovery or file merging. This integration detail must be finalized before multi-product LiteBuild support is implemented.

### 4.2 Unconditional command requirements

Declare the union of requirements for all supported modes of a command. For example, `lookup_raster` includes Fiona even for CSV input, and `transcode_mbtiles` includes cwebp if its near-lossless feature is supported. This conservative preflight policy is intentional and does not change the actual runtime dependencies or Python installation tiers of those commands. A user running a command directly can still use its less demanding features without unrelated libraries, provided the command itself supports that operation.

## 5. Dependency probes

### 5.1 External executables

Preserve the original restricted executable contract:

- `command` is one executable name without whitespace, path separators, shell operators, variable references or expansion syntax. Resolve it from PATH; absolute/relative configured paths are prohibited.
- `version_argument` is exactly one of `--version`, `-version`, `-V`, `version`. No additional arguments; `-v` is prohibited.
- Invoke exactly `[resolved_executable, version_argument]` without a shell.
- Search bounded stdout and stderr for exactly one configured match across both streams. The regex must have exactly one capture group, named `version`. Other parentheses must be noncapturing.
- Parse the complete extracted version with PEP 440; do not guess, rewrite or retry using other extraction rules.
- Every probe has a finite timeout and a fixed bounded output limit, enforced during capture rather than after unlimited buffering. Timeout, excessive output, nonzero exit and ambiguous or invalid version output are ordinary dependency failures.
- Record the resolved path and observed version, where available.

Configuration and PATH are trusted project inputs. The restricted command format is not a security sandbox.

### 5.2 Python libraries

Check distribution metadata and importability in the actual executing Python environment. Use `sys.executable` to launch an isolated child process for each import probe; enforce finite timeout and bounded output. A native import crash must become an ordinary dependency failure rather than terminate the validator.

Report the distribution version and whether its explicitly named module can import. A missing distribution, missing module, import error or incompatible version is not a success. Never infer module names from distribution names. The parent validator must not load the heavy libraries it checks.

The initial version uses explicit distribution names; Conda packages and OpenCV variants may expose different metadata. Support for explicit alternative discovery mechanisms (e.g. a configured module version attribute rather than distribution metadata) needs agreement before broad Conda support is claimed. Do not silently fall back from distribution metadata to an inferred module attribute.

### 5.3 Remaining probe types

R packages, Pillow codec availability and application-level functional compatibility may require more than executable version and Python import probes. In particular, checking R itself does not verify that `rayshader` or `raster` is installed. Define a dedicated constrained R-package probe before claiming full Rayshader readiness; do not permit arbitrary scripts in YAML as a shortcut. Functional feature probes are deferred unless needed for a primary workflow. Report the scope of checks honestly; successful preflight is not a guarantee against all runtime errors.

## 6. Version constraints

Use PEP 440 specifiers and version comparisons. Examples: `>=3.8,<4`, `~=3.8`, `~=3.8.0`, `==3.8.*`. Preserve standard PEP 440 prerelease semantics. Invalid constraints fail configuration validation before probes start. Invalid discovered versions fail the dependency check. Actual constraints must be established and maintained by the owning product; do not invent minimum versions from examples.

## 7. Execution and interface

Expose a reusable Python API returning a structured result and a standalone CLI using the same implementation. Application integrations use the structured result rather than parse console text.

Proposed explicit CLI modes (interface for review):

```bash
validate_environment validate --config shared_tools.yml project.yml
validate_environment validate --config shared_tools.yml project.yml --marker build/.env_valid
validate_environment inventory --config shared_tools.yml --report environment.json
validate_environment capabilities --config shared_tools.yml command_requirements.yml
```

`validate` accepts direct project requirements and/or explicitly selected commands. The command-selection CLI syntax should be finalized with the LiteBuild integration; the API accepts an explicit sequence of canonical identifiers. Existing `-c/--config`, `-m/--marker` and `-v/--verbose` semantics are retained. No automatic argument abbreviation. The original specification is a design, not evidence of an existing deployed CLI; no compatibility aliases are proposed for earlier draft forms.

Validation is quiet on success unless verbose mode or a report is explicitly requested. Ordinary failures are collected and printed to stderr with dependency name, reason, observed version, required constraint and requiring commands. Inventory and capability modes print their reports; they do not require all discovered dependencies to be available. Marker output is valid only in validation mode.

## 8. Results and user experience

Example of an unsuccessful first build (illustrative):

```text
Environment not ready — build not started

GDAL (gdal_translate): executable not found on PATH
  Required by: geo-raster.create_mbtiles
  Project: https://gdal.org/

SciPy: installed 1.9.3; requires >=1.10
  Required by: geo-raster.broad_hillshade
  Project: https://scipy.org/

2 requirements failed. Correct the environment and retry.
```

On success the application proceeds without requiring acknowledgement. On failure it shows the complete result, not just the first missing dependency. For Conda users, diagnostics must not suggest blindly installing or upgrading compiled GIS libraries via pip; link to the product and refer to the installation guide.

### 8.1 Machine-readable report

Proposed JSON report fields:

- Schema version, invocation mode and overall outcome.
- Python version, interpreter path, OS and architecture.
- Explicit selected commands and direct requirements.
- Each checked dependency: canonical name, probe type, resolved executable or module identity, actual version (null if unavailable), status, failure reason, applicable constraints and requiring commands.
- Command readiness and tier readiness, when assessed.

Distinguish missing, unusable, incompatible and not checked. A dependency not selected for validation must not be represented as available. A requested report is written atomically and can include ordinary validation failures. Reports do not act as validation caches or success markers. The existing Build and Render reporters consume these results; no second discovery pass is necessary. Avoid dumping environment variables or credentials.

### 8.2 Supported commands and tiers (secondary)

For capability assessment, probe the declared dependencies of all assessed commands and list those whose complete unconditional requirements are satisfied. Report unavailable commands and their failed dependencies. Do not infer support for unlisted commands.

Tiers are explicitly declared groups, not an implicit hierarchy inferred from names such as Base and Full. Installation tiers describe package bundles; readiness tiers describe validated requirements. A Base installation can support some Full commands if their dependencies are present. Do not claim a tier is ready merely because its package extra was installed. Tier assessment is not needed for the primary preflight path and is deferred.

## 9. Failure and marker contract

| Exit code | Meaning |
|---:|---|
| 0 | Validation succeeded, or requested assessment/report completed reliably. |
| 1 | One or more selected project requirements were not satisfied. |
| 2 | Invalid invocation/configuration or system/validator failure prevented reliable completion. |

Preflight configuration errors fail immediately before any tool probes. Unexpected system integrity errors stop probing. Ordinary environment failures are collected across all selected dependencies. In assessment modes, missing optional dependencies are report data, not exit code 1.

For an explicitly requested marker:

1. Acquire exclusive ownership of the marker path (concurrent use must be rejected or coordinated).
2. Remove a stale marker before configuration validation and probing.
3. Perform validation and any requested report writing.
4. Atomically create an empty marker only after successful completion.
5. Release ownership; on failure leave no marker for this invocation.

An invocation rejected because another invocation owns the marker must not delete the other invocation's marker. Atomic file creation alone does not solve concurrency. Lock mechanism, stale lock handling and path safety require implementation tests. The marker is never read to skip validation; the caller controls invocation timing.

## 10. Implementation plan

| Phase | Deliverable |
|---|---|
| 1 | Standalone strict validator: YAML, executable and Python probes, PEP 440, structured results, diagnostics, exit codes and marker contract. |
| 2 | Unconditional command requirements and project selection; version JSON report from the same results. |
| 3 | LandWeaverServer preflight integration and user-facing failure reporting, including bootstrap and remote execution considerations. |
| 4 | LiteBuild execution-plan integration and multi-product catalog composition. |
| 5 | Audit and ship actual dependency declarations, including R-package validation needed by Rayshader; integrate report output into Build/Render reports. |
| 6 | Secondary inventory, supported-command and optional tier assessment. |

Phases 3–5 must be validated together before claiming first-run readiness for all workflows. No automatic dependency installation, repair, persistent caching, conditional requirements, dedicated environment-management GUI or unrelated package refactoring is in scope.

## 11. Acceptance tests

- A clean supported environment passes and starts the intended operation automatically.
- Missing GDAL, missing Python package and incompatible version are reported together; no build/render work starts.
- A package with installed metadata but failing native import is reported as unusable, without crashing the validator.
- Remote rendering checks the server interpreter and PATH, not the client environment.
- The validator starts without any GIS or other GeoSuite libraries installed.
- Unselected commands do not trigger unrelated dependency checks; all declared dependencies of selected commands are checked regardless of arguments.
- Shared dependencies are probed once, all applicable constraints evaluated and requirement provenance retained.
- Unknown command/dependency, duplicate section/key, malformed regex and invalid version constraint fail before probing.
- Missing executable, timeout, nonzero status, excessive output, ambiguous regex match and invalid discovered version produce collected failures.
- Quiet success, verbose diagnostics, exit codes and requested report/marker behavior are verified in real subprocess tests.
- Failed runs leave no stale success marker; concurrent runs cannot invalidate another invocation's marker.
- Manifest includes actual observed versions, not merely configured minimum versions.
- A report with unavailable optional commands can complete successfully; project validation requiring those commands fails.
- No dependency installation, environment mutation, implicit fallback, inferred version constraint or architectural dependency is introduced.

## 12. Open design decisions

Before implementation, finalize the Python probe metadata strategy for Conda/OpenCV variants, the constrained R-package probe, cross-product catalog composition and LiteBuild command mapping. Establish actual supported version ranges from product testing rather than treating the illustrative examples as production requirements. Determine the installed validator package/entry-point name and how the lightweight preflight is bootstrapped by applications.

This specification revises the supplied `validate_environment.md` executable-validation design. It introduces Python and command requirements, explicit assessment modes and application integration while retaining its strict probe, validation, reporting and marker principles. No implementation or runtime dependency changes are included in this design revision.
