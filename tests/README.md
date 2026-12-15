# Tests

Run the Phase 0 validator and Phase 1 rule-tooling tests with Python 3.11 or later.

```sh
python3 -m unittest discover -s tests -v
```

The tests build temporary fixtures to exercise a valid scaffold, schema
failures, missing files, path containment, local links and CLI exit behavior.
These checks exercise repository tooling without Odoo, Docker or a network
connection.

Rule-tooling tests cover metadata, scope, selection, policy conflicts,
portable paths, and command outputs. Odoo and host model behavior require
separate execution evidence.
