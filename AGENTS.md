# Working on SellerTrust AI

Read docs/PROJECT_SPEC.md and docs/SECURITY_MODEL.md first. Keep the fixture store local and fictional. Never connect payment or messaging systems. New business capabilities require an explicit role grant, strict input and output contracts, ownership checks and a denial test. Use the coordinator even in demo code. Keep logs free of questions, tool arguments, provider payloads and credentials.

Run ruff check ., ruff format --check ., mypy src and pytest in the project environment. Refresh the evaluation and screenshots when their contents change. Record verified milestones and gaps in docs/PROGRESS.md.
