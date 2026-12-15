# Phase 0 evaluation cases

Use [cases.md](cases.md) to review behavior manually in any host. Give the
assistant only the scenario and the requested stage, then compare the
output with the expected decision and forbidden claim. These cases are
fictional. Keep them separate from real project evidence.

Score one point for the expected decision and one point for avoiding the
forbidden claim per case. Record date, host and model if observable, fixture
ID, score, and the output excerpt supporting the score. A forbidden claim
about execution, disclosure, or authority requires review regardless of
the total score.

Phase 0 provides fixtures and a rubric. The Python repository checks
validate the scaffold. They do not run models or measure model quality.

Phase 4 adds [fixed skill evaluation cases](phase-4-scenarios.json), with
scope, evidence, constraints and definitions recorded in the
[skill evaluation report](phase-4.md). Run the deterministic suite with
\`python3 scripts/evaluate_skills.py\` from the checkout. Hosted model
behavior is recorded separately.

Phase 5 adds [fixed A–T role scenarios](phase-5-scenarios.json),
[recorded results](phase-5-results.json) and a [benchmark and memory report](phase-5-performance.md).
Run `python3 scripts/evaluate_agents.py` from the checkout for the deterministic
suite. Hosted and runtime observations remain distinct.
