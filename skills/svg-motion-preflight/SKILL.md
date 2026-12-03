---
name: svg-motion-preflight
description: Audit standalone animated SVG assets before web integration. Use when creating, reviewing, importing, or shipping SVG files that contain SMIL, CSS animation, filters, gradients, references, or inline styles; check XML structure, unsafe content, IDs and references, viewBox, accessible naming, and reduced-motion indicators without executing the asset.
---

# SVG Motion Preflight

Run a bounded, offline preflight on standalone SVG source before integrating it into a web project. The checker is a source heuristic, not a browser renderer, sanitizer, WCAG audit, or proof that an asset is safe.

## Workflow

1. Confirm the SVG file or directory is part of the user's authorized project. Scan only that path.
2. Locate this skill folder in the agent skill directory and run its bundled `scripts/svg_preflight.py PATH` with Python 3.10+. In a clone of this repository, run `python skills/svg-motion-preflight/scripts/svg_preflight.py PATH`. Use `--format json` for CI or `--fail-on warning` when warnings must block a release.
3. Fix errors before use. Review warnings in the asset and its integration context; do not remove requested animation just to silence a finding.
4. For animated SVGs, inspect the reduced-motion behavior in the actual page. External CSS, JavaScript, and runtime state are outside this checker.
5. Open the result in a browser and check a representative desktop and mobile layout, keyboard behavior when interactive, and the reduced-motion preference when available.
6. Report scanned files, ignored paths, unresolved findings, and browser checks separately.

## Finding guide

- **Error**: malformed XML, rejected DTD/entity declaration, script or event-handler content, dangerous `javascript:`/`vbscript:` reference, invalid root, invalid `viewBox`, duplicate IDs, or an input outside the supported size/path limits.
- **Warning**: unresolved local reference, external resource, missing `viewBox`, absent accessible name on an SVG not marked decorative, animation without an embedded reduced-motion indicator, unbounded animation, or `<foreignObject>`.
- `PASS` means only that no configured source rule reported a finding. It is not a security certification or proof of visual, performance, accessibility, or browser compatibility.

## Safety and limitations

The script reads SVG files only, caps each file at 2 MiB, skips common generated/dependency/private directories, rejects symlinks, and uses Python's standard-library XML parser after rejecting DTD/entity declarations. It does not execute scripts, load external URLs, invoke the network, or modify files. It reports paths relative to the selected scan root and never prints SVG contents.

The checks are deliberately conservative. CSS references and motion detection use bounded source patterns; CSS cascade, external stylesheets, scripts, embedded documents, SMIL timing semantics, rendered accessibility, and actual animation behavior require manual/browser review. Read [RULES.md](references/RULES.md) for rule definitions.
