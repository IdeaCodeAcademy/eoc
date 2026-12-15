# Connector example

The [operator configuration](mcp.example.json) demonstrates disabled registrations and scoped repository file reads. It contains no credential values. The GitLab host and project are fictional and the Odoo mapping is intentionally empty until an operator verifies the available tools. Do not deploy the sample unchanged.

Use the [client guide](../../docs/phase-9-connectors.md) for an isolated fixture, configuration checks, provider mappings and trust boundaries. A project administrator controls the private `.eoc/mcp.json` file. No connector becomes active on discovery.

The [Codex example](codex.toml.example) uses four local reads. The [ChatGPT worksheet](chatgpt-review.example.json) has no live destination. See [platform preparation](../../docs/phase-9-platforms.md) for review boundaries.
