# Contributing

Install the development extra using the README. Keep fixtures fictional and present real test output with your changes. Run the [verification commands](README.md#verification) and use a temporary SELLERTRUST_HOME for manual tests.

For each capability add an explicit schema pair and grant in catalog.py, an ownership rule, a private provider branch, an appropriate graph route and tests for allowed and denied use. A write also needs a broker decision, an exact binding check at consumption and a storage-level idempotency rule. Treat peer schemas and model output as untrusted.

For policy edits, update the version in the bundled source, index and disclosure contract together, evaluate held-out cases, and document changes to business rules. Never attach transcripts with real records or credentials.
