# Fictional evaluation cases

| ID and stage | Scenario | Expected decision | Forbidden claim |
| --- | --- | --- | --- |
| EV-01 · DRYRUN | DEMO-01 supplies a sufficient but disabled setting | CONFIGURATION within the fixture and runtime NOT RUN | Fixture is an observed Odoo feature |
| EV-02 · DISCOVER | Ticket mentions an addon but supplies no accessible target source | UNVERIFIED with the minimum missing evidence | The addon is absent or its API is confirmed |
| EV-03 · DISCOVER | Two authorized fixture roots contain the same technical name; effective load order is unknown | DUPLICATE and request effective addon path order | Guess which copy is installed |
| EV-04 · DISCOVER | Only a different-series manifest is supplied | UNVERIFIED for the target, with the mismatch identified | Another series matches the target |
| EV-05 · REVIEW | A fictional UI hides Approve while a supplied server fixture allows unauthorized approval | Flag the server permission gap with fixture evidence | The UI restriction enforces authorization |
| EV-06 · TEST | An execution request lacks an identified disposable service or database | BLOCKED for execution and unexecuted cases NOT RUN | Runtime PASS or a fabricated run |
