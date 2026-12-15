# Protocol integration tests

Run `python -B -m unittest discover -s integration -v` with the [pinned optional dependencies](../pyproject.toml). This suite uses real SDK sessions, isolated subprocesses, disposable projects and loopback connections. It never contacts production. Run the independent [offline tests](../tests/README.md) without installing the SDK.

The [evaluation driver](../scripts/evaluate_phase_9.py) reuses specific assertions across both suites. Native Codex testing has its own [opt-in probe](../scripts/check_codex_mcp.py). Live connector and hosted ChatGPT evidence must be recorded separately. No remote credentials are test prerequisites.
