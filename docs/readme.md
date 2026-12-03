# LiteBuild

> **EXPERIMENTAL — DO NOT USE IN PRODUCTION.** Interfaces may change without backward compatibility. Back up configuration and project files before use; bugs may corrupt them.

# LiteBuild

## Introduction

LiteBuild is a lightweight, configuration-driven build system for managing multi-step data processing pipelines. It is designed for workflows that combine Python utilities, command-line tools, SQL operations, and other processing tasks where rebuilding everything after every change would be expensive or unnecessary.

LiteBuild determines which steps need to run by tracking dependencies, inputs, outputs, and file modification timestamps. When a build is requested, it evaluates the pipeline, identifies steps that are out of date, and executes only the work required to bring the requested target up to date.

Pipelines are defined declaratively in YAML, keeping workflow orchestration separate from the tools that perform the actual processing. Steps can be reused across projects and configured through profiles, allowing the same pipeline to support different datasets, geographic regions, and processing requirements.

LiteBuild emphasizes **predictable execution, incremental rebuilding, transparency, and recoverability**. Its execution plans explain what will run and what is already current, while its logging and provenance facilities help users understand how outputs were produced.

Originally developed for geospatial processing workflows, LiteBuild is a general-purpose orchestration tool suitable for any file-based processing pipeline with expensive or interconnected build steps.

## Features

- **Declarative Configuration:** Define processing steps, dependencies, commands, inputs, and outputs in YAML.
- **Incremental Builds:** Use file modification timestamps to rebuild only outdated steps and their dependents.
- **Dependency-Aware Execution:** Resolve execution order and build only the steps required for a selected target.
- **Profiles and Reuse:** Support multiple datasets and configurations through reusable build profiles and groups.
- **Build Planning:** Preview which steps will execute, which are up to date, and why rebuilding is necessary.
- **Execution Control:** Run builds from the CLI or GUI, stop execution, and distinguish completed, stopped, and failed builds.
- **Logging and Diagnostics:** Capture command output, errors, progress, and execution timings.
- **Provenance:** Generate JSON and Markdown records of inputs, configurations, attribution, and processing history.
- **Application Integration:** Provide reusable PySide6 interfaces integrated with GeoFramework status and console services.
- **Large-Scale Processing:** Efficiently orchestrate expensive, multi-stage workflows while avoiding unnecessary recomputation.

Choose LiteBuild when you want to:

- **Avoid unnecessary processing.** Incremental builds skip current steps and rerun affected downstream steps when inputs or resolved commands change.
- **Keep a complex pipeline understandable.** Named steps, explicit dependencies, and templated commands live in one workflow definition rather than scattered orchestration scripts.
- **Reuse workflows across datasets.** Profiles provide different inputs and parameters; profile groups define explicit collections of runs.
- **Know how long a job may take.** Historical execution times are recorded per step and profile and used for progress estimates. These estimates do not attempt to account for parallel execution.
- **Document your data sources.** Provenance declarations, coverage checks, and generated workflow reports help identify and document external data and configuration inputs.
- **Monitor builds from a GUI or other client.** Structured JSON status-change events avoid the need to parse human-readable logs.

## What LiteBuild Is—and Is Not

LiteBuild is a **deliberately constrained build engine for file-oriented shell workflows**: GIS processing, image transformation, scientific data preparation, and similar tasks that can be expressed as commands with declared inputs and outputs.

It is **not** a general programming language or a replacement for every build system. In particular:

- **No implicit target or “run everything.”** A build needs an explicitly selected target step. An aggregate set of profiles must be declared; LiteBuild does not invent an `ALL` group.
- **No dynamically generated workflow graph.** Steps and dependencies are explicitly defined; wildcard-driven job expansion is outside its scope.
- **No HPC or cloud scheduler.** LiteBuild supports local dependency-based parallel execution, not Snakemake-style cluster and resource orchestration.
- **No automatic discovery of hidden inputs.** A utility that reads an undeclared file can bypass dependency tracking and provenance checking.
- **One primary output per step.** The primary output establishes build state; tools that need richer multi-output semantics may suit another system better.

For compiled cross-platform software, **CMake** is a more natural choice. For dynamically expanded scientific workloads, containers, or cluster execution, consider **Snakemake**.

## How It Works

A LiteBuild configuration declares the workflow, commands, input files, outputs, and profiles. Given an explicitly selected target and profile, LiteBuild:

1. Resolves the dependency graph and expands command templates with the applicable parameters.
2. Determines which steps are stale using declared inputs, output state, and changes to resolved commands or parameters.
3. Runs only the required steps, executing independent branches concurrently when possible.
4. Reports step status, elapsed and historical times, and build results.

A step depends on **step names**, not hard-coded upstream filenames. `{REQUIRES[0]}` and `{INPUTS[0]}` let the workflow pass output paths through the graph:

```yaml
WarpDEM:
  REQUIRES:
    - DEMVRT
  INPUTS:
    - "{REQUIRES[0]}"
  OUTPUT: "{DEM_SOURCE}"
  RULE:
    NAME: create_dem
    COMMAND: gdalwarp {INPUTS[0]} {OUTPUT} {PARAMETERS}
```

Parameter configuration is hierarchical: **Step overrides Profile, which overrides General**. Profiles share a workflow while varying inputs and parameters. Profile groups run their member profiles sequentially; independent steps *within* a profile can run in parallel. Users must ensure concurrently executing commands are safe.

## Provenance and Workflow Documentation

LiteBuild can generate Markdown documentation from its build definition, including a Mermaid dependency diagram, resolved workflow commands, and external input sources.

A **source file** is an input to the resolved workflow that is not produced by another step in that workflow. It may be data or configuration. The optional `PROVENANCE` section describes individual sources or wildcard groups:

```yaml
PROJECT:
  PROVENANCE_CHECK: warn

PROVENANCE:
  usgs_dem:
    INPUT: "{INPUT_DIRECTORY}/USGS_13*.tif"
    DESCRIPTION: USGS 3DEP 1/3 arc-second elevation data.

  color_ramps:
    CONFIG: "{CONFIG_DIR}/*_color_ramp.txt"
    DESCRIPTION: Color-ramp definitions used by the rendering pipeline.
```

`PROJECT/PROVENANCE_CHECK` supports `off` (default), `warn`, or `fail` for missing source documentation. Exact path declarations take precedence over wildcard matches; multiple matching wildcard declarations are ambiguous.

**Provenance accuracy remains the user's responsibility.** LiteBuild checks that declared sources have provenance entries; it cannot verify citations, licenses, attribution requirements, or the correctness of the information supplied. Nor can it detect files used internally by utilities but omitted from the workflow definition.

Generated intermediate files do not require separate source-provenance declarations: their transformation lineage is already represented by the dependency graph.

## Monitoring and Integration

LiteBuild records actual step durations **by profile**, providing a useful baseline for estimating future runs and spotting unexpectedly slow processing. It knows which steps need to run, but its timing estimates do **not** model the effect of concurrent steps on wall-clock completion.

Step status changes are emitted as **structured JSON events**, separate from human-readable logs. A GUI or monitoring client can display live workflow status without parsing console messages.

The same workflow can be invoked through a **CLI**, a **Python API**, or as an isolated **subprocess** from another application.

## Configuration at a Glance

| Section | Purpose |
|---|---|
| `PROJECT` | Project settings, target selection, provenance-check policy |
| `WORKFLOW` | Named steps, dependencies, inputs, commands, primary outputs |
| `GENERAL` | Shared paths, variables, and default parameters |
| `PROFILES` | Dataset-specific values and overrides |
| `PROVENANCE` | Documentation of external data and configuration sources |

See [configuration.md](configuration.md) for configuration details.
