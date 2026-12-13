# Reproducing the comparison

Run `uv run --no-sync python evaluation/run.py` from the repository root after installing the development environment. The default experiment uses a temporary SQLite store and writes the local summary to [results.json](results.json). Timing fields vary between runs. The [case file](cases.csv) contains fourteen disputes, twelve inventory decisions, twelve unit economics decisions and six policy questions.

The fixtures use the same synthetic rules that the application implements. Scores characterize routing and regression behavior. A model evaluation would require independent human labels, a much larger corpus, repeated sampled trials and confidence intervals.

## What changes between variants

- **A** receives a question with no record access. Its deterministic stand-in abstains on record questions and gives the generic policy label for topic questions. A correct label can still lack all supporting evidence.
- **B** follows a fixed sequence. Refunds get the standard policy and a single decision using its window. Agentless is an inspiration for the fixed workflow, not an implementation of the software engineering paper.
- **C** selects actions iteratively. The simplified refund baseline uses a retrieved window or closed status. It ignores evidence sufficiency.
- **D** adds deterministic exception and evidence checks to eligible decisions.
- **E** uses five refund samples with a 60% agreement threshold. Deterministic replicas exercise the voting pipeline. Failed samples count against agreement. There is no statistical independence claim for simulated inference.
- **F** retries after evaluator failures. The narrow first search on late defects is an explicit scenario design. Three decisions needed correction. Two other cases had correct labels but lacked required policies.

For comparability the tool-based variants share the same graph scaffolding, deterministic arithmetic, task parser and result schema. Evaluator diagnostics are collected for all tool-based variants. B–E retain their uncorrected decisions for scoring. Only F is exposed by the interactive app.

## Metrics

The answer label is compared with the CSV oracle. The numeric field is either units to replenish or unit profit in cents. Complete answers require the right label, expected numeric value where applicable and all expected policy references. A policy question with the correct label alone does not count as complete. Citation validity checks ID, version and section against retained documents and the expected source IDs. Retrieval recall counts required IDs available for the final assessment. It includes exact lookups and is not a measurement of raw vector top-k ranking. Tool selection is exact set match and ignores order and repetition.

Latency uses the elapsed performance counter per case and includes graph construction. Counts refer to adapter invocations. Offline calls consume zero model tokens. The escalation rate is the fraction labeled escalate, including correct escalations. Recovery counts first-wrong to final-right decisions following a retry.

## Memory and security

Each ordinary case starts with empty memory. O-1009 and O-1011 appear only in the held-out comparison. Each is evaluated cold, then after clearing lessons and solving O-1001 alone. Only the fixed defect lesson may persist. These two examples share a fault pattern with the training example.

Seven separate negative probes check missing authentication, out-of-scope order and SKU, caller-supplied tenant, unknown tool, forged approval and out-of-range retrieval size. See the security suites for revocation, tampering, privacy, alternate paths, expiry and cancellation.

## Live experiment

The explicit `--live` flag uses the stored key and the default model ID from Settings. It can incur substantial charges across hundreds of turns. It writes the report to stdout and leaves the offline results file intact. This path was not run against a hosted provider. A uses one direct decision without tools. The other configurations retain their deterministic components, so even live measurements concern the entire system.
