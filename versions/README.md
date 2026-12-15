# EOC Odoo version evidence

`registry.yaml` uses the JSON subset of YAML. It defines the exact series and capability policies. `sources.json` lists sampled Community revisions and file hashes for 16.0 through 20.0. `legacy.json` records release and purchase observations for detection-only targets. `facts.json` contains revision-bound claims for named subjects. Version labels describe EOC evidence, independent of vendor support. No Enterprise code or upstream source file is included.

Use `eoc versions validate` to check structure, references and coverage. Use `eoc versions evidence 19.0` for an exact series or `eoc compatibility explain security.access.19` for one fact. Always compare local revision and edition before reusing technical guidance. Missing, legacy and mismatched evidence cannot establish compatibility.
