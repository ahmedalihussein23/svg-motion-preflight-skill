import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "svg-motion-preflight" / "scripts" / "svg_preflight.py"
CLI = Path(__file__).resolve().parents[1] / "scripts" / "svg_preflight.py"
SPEC = importlib.util.spec_from_file_location("svg_preflight", SCRIPT)
svg = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(svg)


class SvgPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def rules(self, path):
        return [x["rule_id"] for x in svg.audit_path(path)["findings"]]

    def test_valid_informative_svg_passes(self):
        p = self.write("mark.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" aria-label="Check"><path id="shape" d="M0 0h1"/></svg>')
        result = svg.audit_path(p)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["files_scanned"], 1)
        self.assertFalse(result["code_executed"])

    def test_decorative_svg_does_not_need_name(self):
        p = self.write("decorative.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" aria-hidden="true"/>')
        self.assertNotIn("missing-accessible-name", self.rules(p))

    def test_missing_viewbox_and_name_are_warnings(self):
        p = self.write("missing.svg", '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/></svg>')
        rules = self.rules(p)
        self.assertIn("missing-viewbox", rules)
        self.assertIn("missing-accessible-name", rules)

    def test_invalid_viewbox_is_error(self):
        p = self.write("bad-box.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 0 10"/>')
        self.assertIn("invalid-viewbox", self.rules(p))

    def test_duplicate_ids_are_error(self):
        p = self.write("dupe.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><path id="x"/><path id="x"/></svg>')
        self.assertIn("duplicate-id", self.rules(p))

    def test_unresolved_fragment_is_warning(self):
        p = self.write("fragment.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><use href="#missing"/></svg>')
        self.assertIn("unresolved-fragment", self.rules(p))

    def test_external_href_is_warning_without_fetch(self):
        p = self.write("external.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><image href="https://example.invalid/img.png"/></svg>')
        result = svg.audit_path(p)
        self.assertIn("external-reference", self.rules(p))
        self.assertEqual(result["network_requests"], 0)

    def test_script_element_is_blocked_and_content_not_echoed(self):
        secret = "SHOULD_NOT_APPEAR_28f19"
        p = self.write("script.svg", f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><script>{secret}</script></svg>')
        rendered = svg.render_markdown(svg.audit_path(p))
        self.assertIn("unsafe-element", rendered)
        self.assertNotIn(secret, rendered)

    def test_event_handler_attribute_is_error(self):
        p = self.write("event.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1" onload="run()"/>')
        self.assertIn("event-handler-attribute", self.rules(p))

    def test_javascript_reference_is_error(self):
        p = self.write("js.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><a href="javascript:alert(1)"><text>x</text></a></svg>')
        self.assertIn("dangerous-reference", self.rules(p))

    def test_doctype_is_rejected_before_xml_parse(self):
        p = self.write("doctype.svg", '<!DOCTYPE svg [<!ENTITY e "x">]><svg xmlns="http://www.w3.org/2000/svg"/>')
        self.assertEqual(self.rules(p), ["doctype-rejected"])

    def test_animated_css_without_reduced_motion_is_warning(self):
        p = self.write("motion.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1" aria-hidden="true"><style>.x{animation:spin 1s infinite}</style><rect class="x"/></svg>')
        rules = self.rules(p)
        self.assertIn("missing-reduced-motion-indicator", rules)
        self.assertIn("unbounded-animation", rules)

    def test_reduced_motion_text_without_media_query_is_not_recognized(self):
        p = self.write("misleading-motion.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><style>/* prefers-reduced-motion: reduce */ .x{animation:spin 1s}</style></svg>')
        self.assertIn("missing-reduced-motion-indicator", self.rules(p))

    def test_nested_title_does_not_name_root_svg(self):
        p = self.write("nested-title.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><g><title>Nested</title></g></svg>')
        self.assertIn("missing-accessible-name", self.rules(p))

    def test_unresolved_aria_labelledby_is_reported(self):
        p = self.write("missing-label-ref.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1" aria-labelledby="missing"/>')
        self.assertIn("unresolved-aria-labelledby", self.rules(p))

    def test_embedded_reduced_motion_marker_is_recognized(self):
        p = self.write("reduced.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1" aria-hidden="true"><style>.x{animation:spin 1s}@media(prefers-reduced-motion: reduce){.x{animation:none}}</style></svg>')
        self.assertNotIn("missing-reduced-motion-indicator", self.rules(p))

    def test_indefinite_smil_is_warning(self):
        p = self.write("smil.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1" aria-hidden="true"><animateTransform attributeName="transform" repeatCount="indefinite"/></svg>')
        rules = self.rules(p)
        self.assertIn("missing-reduced-motion-indicator", rules)
        self.assertIn("unbounded-animation", rules)

    def test_style_external_url_is_warning(self):
        p = self.write("css-url.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><style>.x{fill:url(https://example.invalid/a.svg#x)}</style></svg>')
        self.assertIn("external-reference", self.rules(p))

    def test_invalid_xml_is_error(self):
        p = self.write("broken.svg", '<svg><g></svg>')
        self.assertIn("invalid-svg", self.rules(p))

    def test_oversized_svg_is_rejected(self):
        p = self.root / "large.svg"
        p.write_bytes(b" " * (svg.MAX_FILE_BYTES + 1))
        self.assertIn("file-too-large", self.rules(p))

    def test_directory_scan_skips_dependency_and_private_dirs(self):
        self.write("public.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1" aria-label="x"/>')
        self.write("node_modules/hidden.svg", "not svg")
        self.write("private/hidden.svg", "not svg")
        result = svg.audit_path(self.root)
        self.assertEqual(result["files_scanned"], 1)
        self.assertEqual(result["status"], "PASS")

    def test_symlink_input_is_rejected_or_skipped(self):
        source = self.write("source.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1" aria-label="x"/>')
        link = self.root / "linked.svg"
        try:
            link.symlink_to(source)
        except OSError:
            self.skipTest("symlink creation unavailable")
        with self.assertRaises(ValueError):
            svg.audit_path(link)
        result = svg.audit_path(self.root)
        self.assertEqual(result["files_scanned"], 1)

    def test_cli_json_and_strict_warning_exit(self):
        p = self.write("warning.svg", '<svg xmlns="http://www.w3.org/2000/svg"/>')
        proc = subprocess.run([sys.executable, str(CLI), str(p), "--format", "json", "--fail-on", "warning"], capture_output=True, text=True, check=False)
        payload = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(payload["status"], "REVIEW")
        self.assertIn("missing-viewbox", [f["rule_id"] for f in payload["findings"]])

    def test_script_has_no_network_or_execution_api_imports(self):
        source = SCRIPT.read_text(encoding="utf-8").lower()
        for token in ("import requests", "import urllib", "import socket", "import subprocess", "os.system(", "eval(", "exec("):
            self.assertNotIn(token, source)


if __name__ == "__main__":
    unittest.main()
