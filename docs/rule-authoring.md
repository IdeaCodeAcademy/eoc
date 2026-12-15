# Author and review rules

1. Identify a behavior a reviewer can observe. Search the registry and existing rules for overlap before assigning an unused stable ID.
2. Choose the narrowest category, applicability, and enforcement level. An independently verifiable requirement belongs in its own document. A cross-reference is preferable to restating another rule.
3. Add JSON-compatible YAML metadata between the two opening `---` markers. Use the [metadata contract](rule-metadata.md).
4. Write all required sections. Explain why the rule matters and show both a practical compliant case and its non-compliant counterpart. Use synthetic data and target-verified APIs.
5. Verify version-specific claims and record the [authority and evidence status](rule-verification.md). Record exceptions explicitly, including scope and who can approve them.
6. Register the repository-relative file path in [registry.yaml](../rules/registry.yaml). Add file affinities only where they help selection and use an existing task profile where possible.
7. Run the checks below and inspect that the rule appears in a relevant selection. Resolve unexpected overlaps before accepting the rule.

```sh
python -m eoc rules validate
python -m eoc rules select --task backend --version 20.0 --edition community --path addons/sample/models/order.py
python -m unittest discover -s tests -v
```

## Worked case

A configurable approval limit already exists in the target addon. A proposed rule requiring a second approval model would be too broad. A useful rule asks the author to inspect the existing setting, identify a criterion that configuration cannot meet, and choose a supported extension if needed. Keep the setting discovery claim separate from an actual confirmation test, and use the [source-first rule](../rules/ai/source-first.md) for the evidence workflow.
