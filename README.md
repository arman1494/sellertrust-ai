# SellerTrust AI

**Secure, Feedback-Driven Agentic Intelligence for E-commerce.**

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-286593)
![PySide6](https://img.shields.io/badge/Desktop-PySide6-00796b)
![LangGraph](https://img.shields.io/badge/Workflow-LangGraph-17425b)
![MCP](https://img.shields.io/badge/MCP-Python%20SDK%20v1-225a66)
![SQLite](https://img.shields.io/badge/Storage-SQLite-315172)
[![MIT](https://img.shields.io/badge/License-MIT-526175)](LICENSE)

SellerTrust AI is a Python desktop assistant for investigating returns, stock coverage, unit economics and marketplace rules. A LangGraph agent gathers evidence through a permissioned MCP gateway. A separate evaluator checks each recommendation before the assistant displays it.

**Start with the day-35 laptop case.** All five simulated votes initially agree on the wrong decision. The evaluator identifies a missing policy exception, requests new evidence and changes the recommendation. [Read the executed demo](docs/demo.txt) or [trace the code](docs/REVIEW.md).

**[Quick start](#quick-start) · [Walkthrough](#a-return-on-day-35) · [Architecture](#architecture) · [Evaluation](#offline-evaluation) · [Security model](docs/SECURITY_MODEL.md)**

![SellerTrust dashboard with delivered sales, disputes, inventory alerts and runtime status](docs/screenshots/dashboard.png)

All businesses, records and Northstar Market policies are fictional. The default model is simulated. The only business change available to the assistant is a local replenishment proposal after human review. There is no payment, purchase, refund or customer messaging integration.

## Quick start

Use CPython 3.11 and [uv](https://docs.astral.sh/uv/) for the tested dependency set. The initial install needs a package source. No provider account or API key is required for subsequent offline runs.

```sh
git clone https://github.com/arman1494/sellertrust-ai.git
cd sellertrust-ai
uv sync --locked --extra dev --python 3.11
uv run --no-sync sellertrust demo
uv run --no-sync sellertrust desktop
```

If you already have the checkout, start at `uv sync`. The desktop command requires a graphical session. For a terminal-only review, stop after the demo.

The [terminal demonstration](docs/demo.txt) uses a disposable database, checks a cross-seller denial, runs the same dispute twice, checks inventory, margin and shipping policy, and **denies** the last approval. The final `approval rejected` event is intentional. The desktop creates a persistent workspace at `~/.sellertrust`. Set `SELLERTRUST_HOME` to an empty private directory for a fresh workspace. Clear Experience memory to replay the first failure without resetting the store.

### Try these investigations

| Ask the assistant | Evidence and output |
| --- | --- |
| `Investigate O-1001` | Delivery, complaint, dispute status, standard window, evidence and defect exception |
| `Investigate O-1004` or `O-1005` | Request missing evidence or escalate contradictory evidence |
| `Stock coverage SKU-01` | 8 on hand, 3.8 sold per day, 2.1 days of cover, 72 suggested units |
| `Profit margin SKU-01` | $899.00 revenue, $180.19 unit profit, 20.04% margin, $694.24 break-even target |
| `What is the shipping delay policy?` | A cited passage from fictional policy SHP |
| `Propose 40 units for SKU-01` | A pending request with exact arguments, identity and consequences |

The bounded parser recognizes one order or SKU at a time and six policy topics. Use an order ID for a dispute, a SKU with a profit or cost keyword for finance and `Propose N units for SKU-NN` for a simulation. The assistant does not infer a target from earlier chat messages.

The seeded snapshot covers 100 delivered orders, 30 products, 20 disputes, 10 suppliers and 2,700 daily product sales records across three sellers. The desktop opens Store A with 60 orders and 18 products. The weekly chart uses delivery dates. The separate demand history drives replenishment. The snapshot date is June 30, 2026.

![The assistant shows the day-35 recommendation alongside three policy citations](docs/screenshots/assistant.png)

## A return on day 35

Sellers often have to reconcile a customer claim, a shipping record and multiple versions of a policy. A plausible answer from the first search can still overlook the exception that determines the outcome.

1. Open **Orders & disputes**, search for `O-1001` and double-click the order. The gateway returns a $899 Atlas Laptop 14, delivered May 26, with verified evidence of a defect.
2. On a cold run, the graph deliberately starts a late defect case with only the standard return window. Five deterministic samples agree on **decline**. Unanimity has missed a rule.
3. The evaluator detects the missing DEF policy. Open **Agent activity** and select the Reflexion event to inspect the corrective instruction.
4. The next searches retrieve EVD and DEF. The defect exception covers days 31–60 with verified evidence. The final recommendation is **offer a repair or replacement review**. No refund occurs.
5. The graph saves a fixed, validated lesson for this seller, task and policy version. A subsequent late defect investigation can include the exception on its first pass.

![The actual Reflexion timeline showing the rejected assessment, corrective instruction and retrieval](docs/screenshots/activity.png)

## Architecture

```mermaid
flowchart TD
    UI[PySide6 desktop] --> S[Async application service]
    CLI[Terminal demo] --> H[NativeLangGraphHarness]
    S --> H
    H --> G[LangGraph investigation]
    G <--> M[Offline fixture or live function calling]
    G <--> L[(Scoped corrective lessons)]
    G --> P[Session-bound tool port]
    S --> P
    C[Authenticated stdio MCP client] --> F[Read-only MCP facade]
    P --> X[Execution coordinator]
    F --> X
    X <-->|Simulated proposal only| B[Approval broker]
    B <--> UI
    X -->|Single-use grants| T[MCP SDK sessions]
    T --> O[Orders]
    T --> I[Inventory]
    T --> A[Finance]
    T --> K[Knowledge]
    O & I & A --> D[(Seeded SQLite)]
    K --> V[(Versioned passage vectors)]
    X <-->|Optional public policy ID| R[Reviewed policy mirror]
    X --> Y[Response contracts and audit]
    Y --> P
    Y --> F
```

The **harness** controls session creation, in-process resumption, turn streaming, model and tool accounting, cancellation and termination. The **gateway** decides whether each operation may execute and which fields can leave it. The model receives sanitized task context and eligible function names. It cannot provide tenant identity, mint a grant or answer an approval. A direct desktop read uses the same coordinator as the graph.

The desktop runs Qt on the main thread and an asyncio loop on a worker thread. Qt signals transfer completed snapshots, tool events, incremental answer lines and approval updates. The answer stream consists of validated lines, with progress events during investigation. It does not expose a private reasoning trace.

### Five techniques in one graph

| Technique | Implementation |
| --- | --- |
| ReAct (reason and act) | The [conditional StateGraph](src/sellertrust/graph.py) alternates planning and tool execution. Each observation changes the missing evidence. Live function calling selects among eligible tools. The host binds the target and arguments. Offline mode chooses the first eligible action. |
| RAG (retrieval-augmented generation) | A [knowledge index](src/sellertrust/rag.py) splits documents and stores normalized vectors in SQLite. The graph retrieves evidence for a known policy topic before producing the answer. A missed target gets one reformulation and a larger top-k, followed by exact lookup if needed. Partial matches fall back to the full document. |
| Chain-of-Thought (CoT) inspired structured reasoning | [Pydantic assessments](src/sellertrust/reasoning.py) expose facts, applicable rules, calculations, missing evidence, a decision, citations, a short justification and next actions. Deterministic business rules take precedence. The app never asks for hidden reasoning. |
| Self-Consistency | Refund decisions use five sample calls by default. The full workflow counts only votes matching the rule-supported candidate. Failed or invalid samples stay in the denominator. Below 60% agreement the evaluator requests a retry or escalates. Repeated deterministic votes illustrate control flow only. Agreement is not calibrated confidence. |
| Reflexion | An evaluator checks citations, conflicting status, missing exceptions, calculations, recommendations and agreement. A retry can refresh evidence or resample. Two retries are allowed by default. Exhaustion escalates. Only a verified defect correction enters [memory](src/sellertrust/memory.py). |

Default limits are 24 planning iterations, 16 tool calls and 32 model calls per turn. The private service timeout is eight seconds. A separate 90-second deadline applies to human review. Individual hosted calls have provider timeouts. Reads can recover from transient errors. The graph does not retry a write.

### Calculation and retrieval choices

- **Finance** uses integer cents. Subtract cost, shipping, per-unit advertising and the rounded marketplace fee from selling price. Divide unit profit by price for margin. The conservative break-even target rounds fixed cost divided by one minus the fee rate up to the next cent.
- **Inventory** divides 30-day units by 30. Coverage is stock divided by unrounded demand. Suggested units cover supplier lead time plus 14 days, rounded up, less stock with a floor at zero. Zero sales gives undefined coverage.
- **Knowledge** starts with 1,000 characters, 200 characters of overlap and three hits, with a maximum of ten. These are configurable starting values. Local vectors use normalized term frequencies and a small alias map. A linear cosine scan keeps the small index inspectable. There is no claim of semantic equivalence to hosted embeddings.
- **Imports** stay in a seller-local reference viewer. Use Knowledge base to add or remove a Markdown file or text PDF, rebuild, and search. Uploaded documents cannot become authoritative policies. The six bundled versioned rules are the only agent-visible sources. A policy citation includes document ID, version and section.

[View the inventory screen in dark mode](docs/screenshots/inventory.png)

## Secure MCP connectivity

A REST API exposes application-specific HTTP resources. Function calling lets a model propose a typed operation to its host. The [Model Context Protocol](https://modelcontextprotocol.io/specification/latest/server/tools) standardizes how clients discover and invoke tools across services. A small application with a few local functions may have no need for MCP. Here it provides a testable protocol boundary and a client-facing catalog. None of the three mechanisms establishes permission to view an order on its own.

The [private services](src/sellertrust/protocol.py) use the [Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk) over in-memory streams. Each service initializes a client session, handles real `tools/list` and `tools/call` exchanges, and consumes single-use tickets. There are no independent raw database server launchers.

| Service | Reviewed tools |
| --- | --- |
| Orders | `get_order`, `list_orders`, `get_complaint`, `get_dispute_status` |
| Inventory | `get_inventory`, `list_inventory`, `get_sales_history`, `get_supplier_lead_time`, `calculate_stock_coverage`, `propose_replenishment` |
| Finance | `get_product_costs`, `calculate_profit`, `calculate_margin` |
| Knowledge | `search_policies`, `get_policy` |

### Connect an MCP client

1. Run `sellertrust provision` in the activated environment. Enter a high-entropy secret of at least 32 ASCII characters from a password manager. Only its SHA-256 digest is persisted. Reprovisioning rotates the secret.
2. Configure a **trusted** stdio client to launch the installed `sellertrust` executable with the single argument `serve`. Inject `SELLERTRUST_MCP_TOKEN` through the client's secret facility. Give it the same `SELLERTRUST_HOME` if you overrode the default. Keep secrets out of configuration committed to Git.
3. Initialize and list tools. This facade exposes only `get_inventory`, `get_policy` and `search_policies`. It rechecks the credential on discovery and invocation. A process has a 100-call budget. Unauthenticated startup exits.
4. For a local round trip, register `stdio` under **MCP servers**, enter the token and test. The fixed subprocess runs the installed package in Python isolated mode. Arbitrary command registration is disabled.

To test a compatible Streamable HTTP mirror, register a trusted HTTPS endpoint such as `https://mirror.example.invalid/mcp` with your own host substituted. The probe requires the exact reviewed `get_policy` input and output contracts and a matching fictional RET document. Select the verification checkbox **before** testing to also check subsequent top policy IDs until disconnect. Only a public document ID is sent. Mirror text cannot replace the local policy. No other tools, prompts, resources, roots or sampling requests are relayed. This limited connector has no third-party OAuth support.

### Identity, privacy and approval

The trusted desktop bootstraps a local owner under the current OS user. A stdio client has a separate read-only identity. The [permission matrix](docs/SECURITY_MODEL.md) covers Owner, Analyst, Support and Read-only. The coordinator authenticates a session, checks the explicit grant, validates normalized arguments, verifies ownership, requests approval where needed, executes, validates disclosure and writes a sanitized audit event before returning data.

The database includes synthetic customer contact and payment fields specifically to test exclusion. SQL projections and strict nested response contracts prevent them from reaching the graph. Unknown fields fail closed. Presidio and spaCy are unnecessary for this narrow structured-data design. There is **no automatic PII detection or comprehensive anonymization**. Keep uploads and prompts fictional.

For a proposed replenishment the broker displays the actor, store, action, SKU, quantity and consequence. The trusted user may approve, deny or cancel. An expired decision, changed arguments, different session or reused request fails. Identical seller, SKU and quantity tuples are idempotent. Approval history is session-local. Proposals and sanitized execution audits persist.

![A pending simulated inventory proposal with explicit approve, deny and cancel controls](docs/screenshots/approval.png)

## Live mode

1. In **Settings**, choose Live, enter a tool-calling OpenAI model ID and provide an API key. Apply settings. The application requires an available approved OS keyring backend. An empty field reuses a saved key. The keyring entry is service `sellertrust-ai`, account `openai`.
2. The [HTTPX adapter](src/sellertrust/models.py) uses the [Chat Completions function-calling interface](https://platform.openai.com/docs/guides/function-calling) at the fixed OpenAI origin. Live turns send structured tasks, reviewed business observations, relevant fictional policies and feedback. The host renders validated answers. The integration does not grant the model a shell or arbitrary URL access.
3. Optionally select `text-embedding-3-small` in Knowledge base and rebuild. This sends bundled policy chunks and agent search terms to the [embeddings endpoint](https://platform.openai.com/docs/guides/embeddings). Viewer search remains local. Rebuilds are separate maintenance operations outside turn budgets.
4. Return to Offline to disable hosted inference and query embeddings. Disconnect any explicitly enabled policy mirror separately. Sessions start offline. Provider calls can incur charges. The desktop counts reported chat tokens, excluding embedding usage.

## Offline evaluation

[44 business cases](evaluation/cases.csv) × six configurations, two separate held-out cases and seven independent denial probes. The table comes from the [recorded run](evaluation/results.json) on Windows with Python 3.11.9. Every business trial started with empty experience memory.

| Variant | First correct | Final correct | Complete | Policy IDs found | Simulated calls | Mean ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Direct model fixture | 7 | 7 | 0 | 0/38 | 44 | <0.01 |
| B · Fixed retrieval | 35 | 35 | 34 | 19/38 | 14 | 45.98 |
| C · ReAct + RAG | 37 | 37 | 36 | 28/38 | 156 | 48.49 |
| D · Structured rules | 41 | 41 | 39 | 28/38 | 156 | 47.51 |
| E · Five samples | 41 | 41 | 39 | 28/38 | 212 | 47.67 |
| F · Bounded Reflexion | 41 | 44 | 44 | 38/38 | 247 | 55.03 |

**How to read this.** Correctness compares decision labels. Complete also requires the expected quantity or unit profit and all required references. Recall counts distinct required IDs retained per case after retrieval, including fallbacks. Citation validity checks expected IDs, versions and sections in retained documents. Exact tool selection compares sets of names, ignoring order and repetition.

F retried five cases, corrected three decisions, validated 38/38 emitted citations, matched the expected tool set in 44/44 and escalated one case to a human. Both held-out orders, O-1009 and O-1011, needed one retry cold and zero after learning only from O-1001. **7/7** separately attempted violations were blocked. No provider tokens were consumed.

This experiment tests the mechanisms on curated fixtures. A abstains on unknown records and labels policy questions generically. B and C use the same simplified return-window rule with different retrieval plans. D adds evidence checks. E repeats a deterministic decision, so it cannot demonstrate an accuracy gain from sampling. F deliberately exercises a missing-exception scenario. All tool-based variants share Python arithmetic. The numbers cannot establish real-model quality or generalization. Latencies are one local run including graph construction. See [evaluation notes](evaluation/README.md).

## Verification

The Windows verification run on CPython 3.11.9 passed **58 tests**, including 33 security, boundary and protocol tests. Ruff and mypy passed. The [technical review guide](docs/REVIEW.md) maps each control to its implementation and tests.

```sh
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy src
uv run --no-sync pytest -q
uv run --no-sync python evaluation/run.py
```

[GitHub Actions](.github/workflows/ci.yml) is configured for Windows and Linux without provider keys. The local run used Windows and Qt offscreen. Screenshots are actual widget captures. Set `SELLERTRUST_CAPTURE=1` and run the desktop test to refresh them. The stdio test launches a subprocess. Streamable HTTP is exercised through HTTPX ASGI transport against the SDK server. Hosted APIs are tested with mock transports. macOS, interactive display behavior across platforms, public TLS endpoints, real provider responses and hosted CI remain unverified.

## Repository map

| Path | Responsibility |
| --- | --- |
| [app](src/sellertrust/app.py) · [desktop](src/sellertrust/desktop.py) · [design](src/sellertrust/design.py) · [studio](src/sellertrust/studio.py) | CLI, Qt presentation, visual design and async application service |
| [runtime](src/sellertrust/runtime.py) · [harness](src/sellertrust/harness.py) | Workspace lifecycle and turns |
| [graph](src/sellertrust/graph.py) · [models](src/sellertrust/models.py) · [reasoning](src/sellertrust/reasoning.py) | Orchestration, provider adapters and assessment |
| [gateway](src/sellertrust/gateway.py) · [catalog](src/sellertrust/catalog.py) | Sessions, grants, disclosure, approvals and audit |
| [protocol](src/sellertrust/protocol.py) · [external](src/sellertrust/external.py) | Private MCP services, stdio and Streamable HTTP |
| [business](src/sellertrust/business.py) · [services](src/sellertrust/services.py) | SQLite fixtures, calculations and scoped data access |
| [rag](src/sellertrust/rag.py) · [policies](src/sellertrust/policies) · [memory](src/sellertrust/memory.py) | Knowledge and corrective experience |
| [tests](tests) · [evaluation](evaluation) · [docs](docs) | Verification, experimental data, design records and screenshots |

## Trade-offs and limits

- This is a local engineering demonstration. A process or user with equivalent filesystem privileges can inspect or change SQLite. The gateway does not sandbox arbitrary code. Local state is unencrypted, audit rows are mutable and the trusted desktop assumes a single operator.
- The private services share a process and have no network listeners. This keeps setup small while leaving OS isolation, centralized identity, durable session management and tamper-evident logging for a deployment design.
- The vocabulary and policy rules are intentionally bounded. The compact vector index favors inspectability. Larger corpora need retrieval evaluation, document review, lifecycle management and a scalable index.
- Future work includes independent live-model trials, signed policy releases, accessibility checks on physical desktops and adversarial validation of isolated clients. The optional [Codex App Server](https://developers.openai.com/codex/app-server/) adapter is deferred. Its thread, turn and approval protocol would need independent filesystem, subprocess, network and credential isolation before use here.

See the [technical review guide](docs/REVIEW.md), [threat model](docs/SECURITY_MODEL.md), [engineering decisions](docs/ENGINEERING_DECISIONS.md) and [contribution guide](CONTRIBUTING.md).

## Technical and research references

The workflow uses the [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api), [LangChain recursive splitter](https://docs.langchain.com/oss/python/integrations/splitters/recursive_text_splitter), [MCP tools specification](https://modelcontextprotocol.io/specification/latest/server/tools) and [Qt thread and signal guidance](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html).

The design adapts ideas from [ReAct](https://arxiv.org/abs/2210.03629), [Retrieval-Augmented Generation](https://arxiv.org/abs/2005.11401), [Chain-of-Thought Prompting](https://arxiv.org/abs/2201.11903), [Self-Consistency](https://arxiv.org/abs/2203.11171) and [Reflexion](https://arxiv.org/abs/2303.11366). The fixed-workflow comparison draws inspiration from [Agentless](https://arxiv.org/abs/2407.01489). [AlphaCode](https://arxiv.org/abs/2203.07814) and [SWE-agent](https://arxiv.org/abs/2405.15793) provide further reading on candidate selection and agent interfaces. This project does not reproduce those papers' experiments.

## License

[MIT](LICENSE).
