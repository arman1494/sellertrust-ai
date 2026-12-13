# Implementation record

1. **Workspace and scope.** Established the Python package, locked dependencies and [trust boundaries](SECURITY_MODEL.md).
2. **Data and services.** Seeded three fictional seller accounts, implemented deterministic calculations and vector retrieval, and connected four MCP SDK services.
3. **Gateway.** Added strict disclosure, session and role checks, one-use grants, review deadlines and audit events. The inventory list requires Analyst or Owner access because it includes supplier and velocity data.
4. **Graph.** Added conditional planning, bounded tool execution, structured assessments and a provider interface. The offline provider exercises all four investigations.
5. **Recovery.** Added evaluator feedback, version-scoped corrections and repeatable cold and warm runs.
6. **Desktop.** Exercised ten Qt pages offscreen on Windows. The desktop test captures the [dashboard](screenshots/dashboard.png), [assistant](screenshots/assistant.png), [activity timeline](screenshots/activity.png), [approval](screenshots/approval.png) and [inventory](screenshots/inventory.png).
7. **Verification.** On Windows with CPython 3.11.9, all 58 tests passed, including 33 in the security, boundary and protocol suites. Ruff lint, formatting and mypy passed. Reproduced the [offline demo](demo.txt) and [six-configuration comparison](../evaluation/results.json). The [review guide](REVIEW.md) links features to specific tests.
8. **Deferred work.** Independent process isolation, real provider trials and live third-party MCP endpoint validation remain open.
