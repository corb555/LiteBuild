# LiteBuild Change Log

## 2026-12-19

<!-- deployment:d81404314d0ac70495e44af51cac594765f0a508a1440140762fc62b62e93aa8 -->
### 22:15 — Enable editable mapping keys in LiteBuild forms

Opt in WORKFLOW, REQUIRES, INPUTS, global DIR, global and profile VARS, and all dynamic PARAMETERS mappings to GeoFramework editable keys. Preserve existing validation, defaults, execution behavior and fixed-schema fields.

1 modified file

- ` LiteBuild/schema.py ` — Modified


## 2026-12-10

<!-- deployment:6644de219a3acc6ed9b29350156d9f4205eb598472f240e525312f94246a6210 -->
### Recalculate build ETA at step transitions

Transmit frozen per-step historical durations in ProfileStart, preserving scheduled-only estimates and step-count fallback.


## 2026-12-09

<!-- deployment:1c080e6a560cfb71b7111ed2baf239636cd4d8f0e7a106f9943d7536963b0cf7 -->
### Refine HTML report heading hierarchy

Reduce H2 section headings by 30% from the browser default of 1.5em to 1.05em. Explicitly retain text-only slate styling for H3 workflow group headings. Preserve title, TOC, Markdown and report logic.


<!-- deployment:61d55d5cd825d97476f46f2e8e7fcbbcd9370e00a1acdb7ffda0aaa83e5450b1 -->
### Add branded report writers and explicit table of contents

Add deferred heading-based navigation to Markdown and HTML writers, apply slate branding and dependency diagram colors, and request a depth-three contents section from BuildReporter. Preserve report content and build execution semantics.


## 2026-12-06

<!-- deployment:cfbe6f09d8c4c89532f324e0b55fd101becb218e91604368c6444fcea96a80d6 -->
### Restore workflow command documentation

Resolve raster and vector command documentation through GeoFramework package catalogs without importing command implementations. Preserve reporting when optional catalogs are unavailable. Resolve exact configured option keys and simple shell chains.


## 2026-12-05

<!-- deployment:db79216055983640a2de7fb0270bdc89c5191562fddd503143828e0f3984c197 -->
### Clean up user-facing Build Help

Move internal implementation prose into Technical sections and replace opening descriptions with practical workflow, command, profile and namespace guidance. Preserve all Configuration entries and executable code.


<!-- deployment:270fb9c87d9ce3c89791b37704247ed73f40c6b7fd677d1da49b8c1f340feba9 -->
### Step 6A — shared Build configuration help

Document existing LiteBuild configuration owners and enable automatic Help catalog generation and packaging. No runtime changes.

