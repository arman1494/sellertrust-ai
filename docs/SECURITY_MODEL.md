# Trust boundaries

The signed-in operating system user controls the local demonstration and its files. The desktop is a trusted host for a single demo owner. Other tenants exist to test scoping. The model, user text, imported documents and MCP clients have no ambient authority. Only the host provisions identities and resolves human decisions.

Keep seller operations behind one coordinator. Expose a narrow read-only stdio facade. Private business servers have no public listeners. An MCP handshake alone does not establish a seller identity. Do not run untrusted code in this process or treat this application as a sandbox.

## Permission matrix

| Capability | Owner | Analyst | Support | Read-only |
| --- | :---: | :---: | :---: | :---: |
| Search and read fictional policy documents | Yes | Yes | Yes | Yes |
| Stock for one owned SKU | Yes | Yes | Yes | Yes |
| Orders, complaints and dispute status | Yes | — | Yes | — |
| Inventory list, velocity, supplier and stock coverage | Yes | Yes | — | — |
| Unit economics and margin | Yes | Yes | — | — |
| Simulated replenishment proposal | Approval | — | — | — |
| Desktop administration and mirror activation | Yes | — | — | — |

Authorization comes from [explicit grants](../src/sellertrust/catalog.py). A new tool receives no role grants automatically. The local composition root creates a random owner credential and a revocable eight-hour session scoped to Store A. Support and Analyst roles can be provisioned by a trusted embedding host and are tested through injected identities. The desktop does not offer a privilege switch. The stdio launcher checks a separately provisioned high-entropy secret against a local digest before creating a read-only session. It rechecks before listing and invoking tools. Restarting the process discards sessions and pending decisions.

## Boundary sequence

1. Authenticate a provisioned principal. Validate session and seller workspace. Enforce the caller's tool budget and role allowlist.
2. Limit canonical JSON arguments to 2,048 ASCII characters. Validate a strict, frozen Pydantic input object. Extra keys, identity overrides and implicit coercion fail. Check the tenant and resource with bound SQL parameters.
3. For a write, suspend on a future for at most 90 seconds. A trusted human decision must refer to the same session and pending random request ID. Cancellation, denial, expiration or duplicate responses cannot mint a fresh grant.
4. Mint a one-use opaque ticket. The private service consumes it, rechecks identity, ownership and permission, and compares normalized write arguments, actor, seller, deadline and operation against the approved snapshot. A unique constraint prevents duplicate proposals. An already committed local proposal cannot be rolled back by cancelling the transport.
5. After the call, check the session again, enforce an exact nested response contract and check returned identifiers. For an enabled mirror, verify the top public policy against its reviewed schema and local text. Remote content is never substituted for local text.
6. Emit the reviewed result after a local audit insert. Audit columns are timestamp, provisioned actor, known tool name or unknown, outcome and milliseconds. User questions, arguments, raw payloads, exception details, grants, approvals and provider secrets are excluded from the audit. Pre-session connection failures are outside this table.

## Data classes and release rules

| Class | Examples | Boundary |
| --- | --- | --- |
| Public | Fictional policy ID, version, passage, source and similarity | Knowledge tools. Optional peer receives only a reviewed policy ID. |
| Business internal | Product, delivery date and age, complaint category, evidence status, stock, supplier and cost totals | Only tool-specific projections within the role and tenant. Enabled hosted inference can receive the current task's observations. |
| Sensitive | Synthetic buyer email and street address, payment reference, raw complaint note, local imports | Fields remain outside model-visible projections. Custom documents remain in the local reference viewer. |
| Secret | Provider key, client secret, session tokens and one-use tickets | Host authentication or transport only. API keys require an approved OS credential backend. |

The [provider projections](../src/sellertrust/services.py) select explicit fields and never select contact details. Orders expose references, product, value, delivery and status. Complaints expose category and evidence enums. Inventory outputs distinguish basic stock, 30-day totals, supplier lead time and computed coverage. Finance outputs distinguish input costs, profit and margin. A simulated write returns only a creation flag. The [catalog](../src/sellertrust/catalog.py) is the authoritative per-tool schema.

The UI shows the typed question locally. The model sees a parsed task, reviewed observations, relevant policy passages and fixed feedback. Graph tracing is disabled within execution. No external checkpointer is installed. The reusable memory table admits a fixed reviewed correction by seller, task and policy version. Expired records are ignored and reset deletes the seller's lessons. Model text cannot change permissions or approvals.

## Limits and failure modes

- Python imports, Qt code, local files and the host account belong to the trusted computing base. An actor with the same OS privileges could replace the digest, edit SQLite or patch the process. This design offers no process isolation or remote authentication for the desktop.
- The allowlist protects structured fields. It cannot recognize a secret pasted into an allowed free-text field. Upload only fictional files. PDF processing has file, page and extracted length limits but no parser sandbox or OCR. Imported text is unencrypted on disk.
- Trusted operators must review endpoint ownership and network reachability before registration. HTTPS does not establish business authorization. An endpoint can observe requested public policy IDs and timing. Registration is local, with no arbitrary command launcher, no cross-provider forwarding and no raw model-selected URLs. HTTP was tested in-process. Use independent network egress controls for deployment.
- The argument cap applies after SDK decoding. It is not a transport-level denial-of-service defense. Timeouts bound waits. SQLite and background network work can finish after cancellation. Audit writes are not transactionally coupled to proposal writes. There is no durable approval queue or tamper-resistant retention.
- Real stores require managed identities, account lifecycle, tenant isolation outside this process, stronger rate limits, secure document ingestion, encrypted storage, redacted operational telemetry, retention policies and independent testing.
