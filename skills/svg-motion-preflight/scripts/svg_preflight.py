#!/usr/bin/env python3
"""Offline, bounded source checks for standalone SVG assets."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

MAX_FILE_BYTES = 2 * 1024 * 1024
SKIP_DIRS = {".git", ".venv", "build", "dist", "node_modules", "private", "vendor"}
DECLARATION = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
URL_REF = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE | re.DOTALL)
ANIMATION_DECL = re.compile(r"\b(?:animation(?:-[\w-]+)?|transition(?:-[\w-]+)?)\s*:", re.I)
UNBOUNDED = re.compile(r"(?:repeatCount\s*=\s*['\"]?indefinite|\b(?:animation(?:-[\w-]+)?\s*:[^;{}]*\binfinite\b))", re.I)
EVENT_ATTR = re.compile(r"^on[a-z0-9_-]+$", re.I)
REDUCED_MOTION_QUERY = re.compile(r"@media\s*\([^)]*prefers-reduced-motion\s*:\s*reduce\s*\)", re.I)


def local_name(value: str) -> str:
    return value.rsplit("}", 1)[-1].lower()


def _add(findings: list[dict], file_name: str, rule_id: str, severity: str, message: str) -> None:
    findings.append({"file": file_name, "rule_id": rule_id, "severity": severity, "message": message})


def _check_reference(value: str, file_name: str, ids: set[str], findings: list[dict]) -> None:
    value = value.strip().strip("\"'")
    if not value:
        return
    lowered = value.lower()
    if lowered.startswith(("javascript:", "vbscript:")):
        _add(findings, file_name, "dangerous-reference", "error", "A script-capable URL scheme is present; remove the reference.")
    elif lowered.startswith("data:"):
        _add(findings, file_name, "data-reference", "warning", "An embedded data URI is present; review its media type and contents separately.")
    elif value.startswith("#"):
        if value[1:] not in ids:
            _add(findings, file_name, "unresolved-fragment", "warning", "An internal reference points to an ID that is not declared in this SVG.")
    else:
        parsed = urlsplit(value)
        if parsed.scheme or parsed.netloc or not value.startswith("#"):
            _add(findings, file_name, "external-reference", "warning", "A non-fragment resource reference is present; the checker did not fetch it.")


def audit_file(path: Path, relative_name: str) -> list[dict]:
    findings: list[dict] = []
    try:
        size = path.stat().st_size
    except OSError:
        _add(findings, relative_name, "unreadable-file", "error", "The SVG file could not be read.")
        return findings
    if size > MAX_FILE_BYTES:
        _add(findings, relative_name, "file-too-large", "error", "The file exceeds the 2 MiB per-file safety limit.")
        return findings
    try:
        raw = path.read_bytes()
    except OSError:
        _add(findings, relative_name, "unreadable-file", "error", "The SVG file could not be read.")
        return findings
    if DECLARATION.search(raw):
        _add(findings, relative_name, "doctype-rejected", "error", "DTD and entity declarations are rejected; remove the declaration before scanning.")
        return findings
    try:
        root = ET.fromstring(raw)
    except (ET.ParseError, ValueError, RecursionError):
        _add(findings, relative_name, "invalid-svg", "error", "The file is not well-formed XML.")
        return findings
    if local_name(root.tag) != "svg":
        _add(findings, relative_name, "invalid-svg", "error", "The document element is not `<svg>`.")
        return findings

    nodes = list(root.iter())
    ids: set[str] = set()
    duplicate_ids: set[str] = set()
    for node in nodes:
        for key, value in node.attrib.items():
            if local_name(key) == "id":
                if value in ids:
                    duplicate_ids.add(value)
                ids.add(value)
    for _duplicate in sorted(duplicate_ids):
        _add(findings, relative_name, "duplicate-id", "error", "Duplicate element IDs can make local SVG references ambiguous.")

    reference_values: list[str] = []
    css_chunks: list[str] = []
    has_smil_motion = False
    has_unbounded_smil = False
    for node in nodes:
        tag = local_name(node.tag)
        if tag == "script":
            _add(findings, relative_name, "unsafe-element", "error", "A `<script>` element is present; it was not executed.")
        elif tag == "foreignobject":
            _add(findings, relative_name, "foreign-object", "warning", "`<foreignObject>` embeds content that needs a separate security and compatibility review.")
        if tag in {"animate", "animatemotion", "animatetransform", "set"}:
            has_smil_motion = True
            if node.attrib.get("repeatCount", "").lower() == "indefinite" or node.attrib.get("repeatDur", "").lower() == "indefinite":
                has_unbounded_smil = True
        for key, value in node.attrib.items():
            attr = local_name(key)
            if EVENT_ATTR.fullmatch(attr):
                _add(findings, relative_name, "event-handler-attribute", "error", "An inline event-handler attribute is present; remove it and bind behavior in reviewed application code.")
            if attr in {"href", "base"} and value:
                if attr == "href":
                    reference_values.append(value)
                else:
                    _add(findings, relative_name, "external-reference", "warning", "An `xml:base`/`base` attribute can change reference resolution; review it in context.")
            if attr == "style":
                css_chunks.append(value)
        if tag == "style" and node.text:
            css_chunks.append(node.text)
    for css in css_chunks:
        for match in URL_REF.finditer(css):
            reference_values.append(match.group(2))
    for value in reference_values:
        _check_reference(value, relative_name, ids, findings)

    view_box = root.attrib.get("viewBox") or root.attrib.get("viewbox")
    if not view_box:
        _add(findings, relative_name, "missing-viewbox", "warning", "The root SVG has no `viewBox`; verify scaling and cropping in the consuming layout.")
    else:
        try:
            parts = [float(part) for part in re.split(r"[\s,]+", view_box.strip()) if part]
            if len(parts) != 4 or not all(math.isfinite(part) for part in parts) or parts[2] <= 0 or parts[3] <= 0:
                raise ValueError
        except ValueError:
            _add(findings, relative_name, "invalid-viewbox", "error", "The root `viewBox` must contain four finite numbers and positive width and height.")

    root_role = root.attrib.get("role", "").lower()
    decorative = root.attrib.get("aria-hidden", "").lower() == "true" or root_role in {"presentation", "none"}
    has_root_label = bool(root.attrib.get("aria-label", "").strip() or root.attrib.get("aria-labelledby", "").strip())
    has_title_or_desc = any(local_name(n.tag) in {"title", "desc"} and (n.text or "").strip() for n in list(root))
    labelledby = root.attrib.get("aria-labelledby", "").split()
    for label_id in labelledby:
        if label_id not in ids:
            _add(findings, relative_name, "unresolved-aria-labelledby", "warning", "The root `aria-labelledby` references an ID that is not declared in this SVG.")
    if not decorative and not has_root_label and not has_title_or_desc:
        _add(findings, relative_name, "missing-accessible-name", "warning", "No root accessible name or non-empty `<title>`/`<desc>` was found; mark decorative assets explicitly when appropriate.")

    embedded_css = "\n".join(css_chunks)
    css_motion = bool(ANIMATION_DECL.search(embedded_css))
    has_motion = css_motion or has_smil_motion
    if has_motion and not REDUCED_MOTION_QUERY.search(embedded_css):
        _add(findings, relative_name, "missing-reduced-motion-indicator", "warning", "Recognized motion is present but no `prefers-reduced-motion` marker appears in embedded CSS; review the final page behavior.")
    if has_unbounded_smil or (css_motion and UNBOUNDED.search(embedded_css)):
        _add(findings, relative_name, "unbounded-animation", "warning", "An indefinite animation repeat marker is present; verify a pause, stop, or reduced-motion path in context.")
    return findings


def _excluded(relative: Path) -> bool:
    return any(part in SKIP_DIRS or part.startswith(".") for part in relative.parts[:-1])


def audit_path(path: Path) -> dict:
    if path.is_symlink():
        raise ValueError("symlink inputs are not scanned")
    try:
        root = path.resolve(strict=True)
    except OSError as exc:
        raise ValueError("input path does not exist or cannot be resolved") from exc
    if root.is_file():
        candidates = [root] if root.suffix.lower() == ".svg" else []
        scan_root = root.parent
    elif root.is_dir():
        scan_root = root
        candidates = []
        for candidate in root.rglob("*"):
            try:
                relative = candidate.relative_to(root)
            except ValueError:
                continue
            if _excluded(relative) or candidate.is_symlink() or not candidate.is_file() or candidate.suffix.lower() != ".svg":
                continue
            candidates.append(candidate)
    else:
        raise ValueError("input must be an SVG file or directory")
    candidates.sort(key=lambda p: p.relative_to(scan_root).as_posix())
    all_findings: list[dict] = []
    scanned = 0
    for candidate in candidates:
        try:
            candidate.resolve(strict=True).relative_to(scan_root)
        except (OSError, ValueError):
            continue
        scanned += 1
        all_findings.extend(audit_file(candidate, candidate.relative_to(scan_root).as_posix()))
    errors = sum(f["severity"] == "error" for f in all_findings)
    warnings = sum(f["severity"] == "warning" for f in all_findings)
    status = "FAIL" if errors else "REVIEW" if warnings else "PASS"
    return {
        "schema_version": 1,
        "scope": "standalone-svg-source-only",
        "root_name": scan_root.name,
        "files_scanned": scanned,
        "findings": all_findings,
        "summary": {"errors": errors, "warnings": warnings},
        "status": status,
        "code_executed": False,
        "network_requests": 0,
        "files_written": 0,
    }


def render_markdown(result: dict) -> str:
    lines = [f"# SVG motion preflight: {result['root_name']}", "", f"Status: **{result['status']}** · SVG files scanned: {result['files_scanned']} · Errors: {result['summary']['errors']} · Warnings: {result['summary']['warnings']}", "", "Scope: standalone SVG source only. This is not a browser, accessibility, security, or performance certification."]
    for finding in result["findings"]:
        lines.append(f"- **{finding['severity'].upper()} `{finding['rule_id']}`** `{finding['file']}` — {finding['message']}")
    if not result["findings"]:
        lines.extend(["", "No configured source finding was reported."])
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="one SVG file or a directory to scan")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--fail-on", choices=("none", "warning", "error"), default="error", help="CI exit threshold; default fails on errors only")
    args = parser.parse_args(argv)
    try:
        result = audit_path(args.path)
    except ValueError as exc:
        parser.error(str(exc))
    sys.stdout.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n" if args.format == "json" else render_markdown(result))
    if result["summary"]["errors"]:
        return 1
    if args.fail_on == "warning" and result["summary"]["warnings"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
