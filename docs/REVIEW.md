# Technical review guide

## Trace one decision

Start with the [captured demo](demo.txt) and compare the two investigations of O-1001. The first takes six tool calls and sixteen simulated model calls. The second still makes six tool calls. The verified lesson saves a round of five simulated assessments.

| Question | Implementation | Evidence |
| --- | --- | --- |
| What can the model decide? | [Planner and conditional routing](../src/sellertrust/graph.py) and [model adapters](../src/sellertrust/models.py) | [Reverse-order selection, failure and cancellation tests](../tests/test_workflow.py) |
| What determines a refund outcome? | [Rule evaluation and voting](../src/sellertrust/reasoning.py) | [Return cases and expected policies](../evaluation/cases.csv) |
| Why does a second investigation behave differently? | [Seller, version and expiry checks](../src/sellertrust/memory.py) | [Held-out cases](../evaluation/results.json) |
| Where does authorization happen? | [Coordinator and broker](../src/sellertrust/gateway.py) and [explicit catalog](../src/sellertrust/catalog.py) | [Denial matrix and replay checks](../tests/test_security.py) |
| Can a different transport skip the gateway? | [Private SDK sessions](../src/sellertrust/protocol.py) and [public facade](../src/sellertrust/external.py) | [Stdio authentication](../tests/test_protocol.py) and [HTTP adapter tests](../tests/test_adapters.py) |
| How does the desktop stay responsive? | [Worker thread, signal delivery and turn lifecycle](../src/sellertrust/studio.py) | [Qt integration test](../tests/test_desktop.py) |

## Reproduce the boundaries

Run the [quick start](../README.md#quick-start), then run these tests from the repository root.

```sh
uv run --no-sync pytest -q tests/test_security.py tests/test_boundaries.py tests/test_protocol.py
```

The [boundary tests](../tests/test_boundaries.py) inject a second seller, an in-flight revocation, altered response fields and an inconsistent policy mirror. They also verify that a consumed ticket cannot execute a second time.

## Interpret the results

The seeded business rules and scenario labels share the same design assumptions. The late-defect search omission is deliberately reproducible. The [comparison](../evaluation/README.md) measures which mechanisms recover the expected answers. No hosted model quality, production security guarantee or customer impact is inferred. The [security model](SECURITY_MODEL.md) lists trust assumptions and residual risks.
