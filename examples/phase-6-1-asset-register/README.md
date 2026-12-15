# Phase 6.1 synthetic asset register

[The addon](eoc_demo_asset_register/README.md) is the offline reference fixture for the Phase 6.1 asset registration task. [Source analysis and runtime evidence](../../docs/phase-6-1-module.md) document its scope and validation. The addon can be installed on its own in a disposable Odoo 20.0 Community database.

The [Compose file](compose.yaml) provides an isolated reproduction layout. [Observed results](runtime-evidence.json) record the install, upgrade and tested business behaviors.

The project-local asset workflow manifest and task exercise the approval-bound native evaluation up to the design approval gate. See the [native verification procedure](../../docs/phase-6-1-native.md) for the opt-in command and the published evidence scope.
