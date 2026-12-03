# SVG Motion Preflight

An offline Agent Skill and Python CLI for checking standalone animated SVG source before it is added to a web interface.

## Problem

SVG animation guidance usually helps create motion. Teams also need a repeatable source check before integrating exported SVG files: malformed XML, unsafe elements, broken local references, missing accessible naming, and motion that lacks an embedded reduced-motion cue can otherwise be missed in review.

## What it does

- Parses standalone SVG as XML without rendering or executing it.
- Flags script elements, inline event handlers, and script-capable URL schemes.
- Checks duplicate IDs, unresolved local fragment references, `viewBox`, and non-fragment resource references.
- Reports missing accessible naming unless the asset is explicitly decorative.
- Detects common CSS/SMIL motion and warns when no embedded `prefers-reduced-motion` marker is present; it also warns about indefinite loops.
- Provides Markdown/JSON output, an optional warning threshold for CI, and bounded directory scanning.

## Differentiation

The `svg-animation` skill in `iart-ai/web-animation-skills` teaches SVG motion techniques. SVG Skills repositories also focus on creating or editing SVGs. This project focuses on a separate integration step: deterministic, offline source preflight with explicit limits. It does not generate animation, sanitize files, render a browser page, or certify security/accessibility. The skills.sh listing reported 4.2K installs for `svg-animation` when checked on 2026-12-03; that is a skill-specific installs figure, not repository stars or proof of demand for this checker.

## Install

Requires Python 3.10+ for the CLI. The skill itself is plain Markdown.

```bash
npx skills add ahmedalihussein23/svg-motion-preflight-skill --skill svg-motion-preflight -a codex --copy -y
```

The command uses the Vercel `skills` CLI. `--copy` installs files instead of symlinking them; omit `-a codex` or select another agent supported by the CLI. Run `npx skills add --help` for current target names.

Manual installation:

- **Codex:** copy `skills/svg-motion-preflight/` to `.agents/skills/svg-motion-preflight/` in the project (or `~/.agents/skills/` for user scope).
- **Claude Code:** copy the folder to `.claude/skills/svg-motion-preflight/` in the project (or the configured user skills directory).
- **ChatGPT:** this repository does not claim direct import into ChatGPT. If your workspace offers a custom skill upload, package the skill folder according to that feature's current instructions.
- **Other agents:** use only if the client supports the Agent Skills `SKILL.md` folder format; runtime behavior has not been tested here.

## Quick start

```bash
python skills/svg-motion-preflight/scripts/svg_preflight.py path/to/icon.svg
python skills/svg-motion-preflight/scripts/svg_preflight.py public/icons --format json --fail-on warning
```

Exit status is nonzero for errors by default. `--fail-on warning` also fails when any warning exists; `--fail-on none` reports findings without failing on warnings (errors still fail).

To invoke the installed skill, ask your coding agent to preflight the standalone SVG source files in your project and summarize findings without editing the files.

## Sample output

Run `python skills/svg-motion-preflight/scripts/svg_preflight.py examples/samples --format markdown`. The bundled examples intentionally produce findings so users can see report shape and severity.

## Compatibility

| Target | Definition present | Runtime installation tested |
|---|---:|---:|
| Agent Skills folder format | Yes (metadata + `SKILL.md`) | Format structure checked; formal external validator not run |
| Codex via `skills` CLI | Yes | Install and copied CLI execution tested; agent runtime not tested |
| Claude Code via `skills` CLI/manual copy | Documented | No |
| ChatGPT direct import | Not claimed | No |
| Cursor, Copilot, Gemini CLI | Not claimed | No |

The Python CLI uses the standard library and has no third-party dependency.

## Tests

```bash
python -m unittest discover -s tests -v
python -m py_compile scripts/svg_preflight.py skills/svg-motion-preflight/scripts/svg_preflight.py
```

The suite covers valid and malformed XML, unsafe constructs, IDs/references, viewBox, naming, CSS/SMIL motion cues, size bounds, symlinks, excluded directories, CLI output, and checks that the script does not use network/execution APIs.

## Limitations and safety

- Source checks are heuristic and intentionally do not fetch linked assets, resolve external CSS/JS, or launch a browser.
- A reduced-motion marker in the SVG source does not prove that the consuming page honors the user's preference.
- A clean report is not a security, accessibility, standards, or performance certification.
- The scanner reads local files only, caps each SVG at 2 MiB, skips common dependency/build/private folders during directory scans, does not follow symlinks, executes no input code, makes no network requests, and writes no report files.
- Review findings in context; do not upload private assets to public issue trackers.

## License and attribution

MIT. Original implementation and documentation. The project is not affiliated with the Agent Skills maintainers, Vercel, or the projects listed as comparison references.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Keep the tool offline, bounded, dependency-free, and explicit about heuristic limits. Add a regression test for each new rule.
