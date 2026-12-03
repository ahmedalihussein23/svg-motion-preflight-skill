# Contributing

1. Keep checks deterministic and offline; do not fetch referenced resources or execute SVG content.
2. Add a focused unit test for each rule and document false-positive limitations.
3. Run `python -m unittest discover -s tests -v` and `python -m py_compile scripts/svg_preflight.py`.
4. Do not include private customer assets, secrets, or generated telemetry.
5. Propose new heuristics with examples of both a flagged case and a safe case.
