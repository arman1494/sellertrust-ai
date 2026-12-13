# Product scope

SellerTrust AI is a local investigation workspace for a single operator managing a fictional marketplace store. Given an order, SKU or policy topic, the assistant gathers the minimum reviewed observations needed for a recommendation. It identifies missing evidence, provides references for policy claims and escalates unresolved decisions.

| Investigation | Evidence | Expected outcome |
| --- | --- | --- |
| Refund or dispute | Order age, complaint, evidence, status and applicable exceptions | Cite the rule, request evidence, recommend review or escalate |
| Inventory | Stock, 30 days of demand and supplier lead time | Calculate coverage and a suggested replenishment quantity |
| Profitability | Unit price, fee rate, product cost, shipping and advertising | Calculate profit, margin and a conservative break-even target |
| Policy | Versioned fictional Northstar Market documents | Return the relevant cited rule |

## Operating constraints

- The default workflow must work offline after installation. Offline model outputs are deterministic simulations.
- All business operations require a scoped session, an explicit grant and validated inputs and outputs. A single simulated replenishment proposal requires human approval. Customer communication and financial transactions are outside the application.
- Evaluator feedback can change the next evidence request. It cannot grant permissions or bypass approvals.
- The model receives structured task data. Customer contact information, raw intake notes, local uploads and private reasoning are excluded.
- The desktop and MCP client are separate identities. The local OS user, application package and data files form the trusted host.

See [security boundaries](SECURITY_MODEL.md), [implementation milestones](IMPLEMENTATION_PLAN.md) and [verification evidence](REVIEW.md).
