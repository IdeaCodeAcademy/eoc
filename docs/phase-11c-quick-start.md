# EOC runtime quick start

Use a new disposable project on a POSIX host with a local Docker socket.
Select the QA or full profile in a managed project. The CLI never pulls images. Preload the reviewed image digests listed by
`eoc runtime list`. Supply `$SOURCES/<series>/community.tar.gz` from the exact
Community commit listed in the registry. Confirm the SHA-256 first.
Never supply customer modules, production data or private editions.

For 16.0–18.0 the pinned 19.0 dependency image supplies the OS and Python,
with the packaged Odoo tree masked. Supply the additional PyPI wheels listed
by `eoc runtime list` in `$SOURCES/wheels/`. The 16.0 profile requires
decorator 4.4.2 and Werkzeug 2.0.2. Both 17.0 and 18.0 require decorator 5.1.1.
Each series runs its own Community archive.

```sh
eoc runtime list
eoc runtime doctor --sources "$SOURCES"
eoc runtime validate --version 20.0 --sources "$SOURCES" --authorize-disposable
eoc runtime status
eoc runtime report --format html > matrix.html
eoc compatibility reconcile
eoc compatibility coverage
eoc platform doctor
```

For several versions use `--versions 16.0,17.0,18.0,19.0,20.0 --concurrency 1`.
Authorization covers only the selected disposable run. Omit the authorization
flag for inspection commands. A browser run additionally needs `--browser`
and a trusted Node.js installation with playwright-core and Chrome or Chromium.
Set NODE_PATH to the trusted module directory if needed. The single 20.0 example
returns PARTIAL without independent transfer receipts. Run the full matrix with
--browser to include those checks. Inspect each stage and cleanup receipt.
If interrupted, use `eoc runtime cleanup --run-id ID --authorize-disposable`
in the same private project. Keep local logs and receipts private. A synthetic
application transfer never demonstrates a complete database upgrade.
