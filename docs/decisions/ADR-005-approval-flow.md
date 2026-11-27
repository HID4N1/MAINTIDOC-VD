# ADR-005: Explicit, durable human approval before ticket creation

- **Status:** Accepted
- **Recorded:** 2026-11-27
- **Original decision date:** Not captured; this is a retrospective record
- **Human decision-maker:** Sayakoul Diyae eddine, repository owner, maintainer, and accountable approver for the workflow design
- **AI contribution:** The AI can prepare a ticket draft and surface operational context. AI assistance also implemented workflow guards and this record, but it cannot approve or create a ticket without the human-controlled review path.

## Decision

Treat ticket creation as a privileged, human-approved action:

1. Persist the exact draft and its canonical payload hash in SQLite.
2. Interrupt the durable LangGraph workflow and show the equipment, title, description, references, and open tickets for review.
3. Accept approval or rejection only through `POST /reviews`, bound to the server-side actor, thread, draft ID, version, and payload hash. Chat text never counts as approval.
4. On approval, mint an opaque token and call `create_ticket` through the MCP stdio boundary.
5. Revalidate caller identity, token, latest draft version, actor, thread, status, and content hash in the MCP-side database operation.
6. Derive an idempotency key from draft ID and version so retries or double clicks return the same ticket.
7. Audit the decision and outcome without storing the token or technician photo.

For the local demo the human actor is the server-managed `local-demo-actor`; production RBAC is explicitly out of scope.

## Alternatives rejected

- **Treating “yes” or similar chat text as consent:** rejected because conversational ambiguity must not trigger a side effect.
- **Creating a ticket immediately after drafting:** rejected because the human must inspect the exact payload and related operational context first.
- **A client-only confirmation flag:** rejected because it can be forged and does not survive restart safely.
- **An approval token not bound to content and version:** rejected because the draft could change after approval.
- **At-most-once behavior without replay support:** rejected because a lost response or double click could create duplicates or leave the result unknown.
- **Giving the model direct database write access:** rejected in favor of a narrow MCP tool whose server independently rechecks authorization and payload integrity.

## Evidence

- [`maintidoc/graph.py`](../../maintidoc/graph.py) persists the draft, interrupts for review, and calls MCP only after approval.
- [`maintidoc/api.py`](../../maintidoc/api.py) separates `/turns` from `/reviews`, rejects chat approval phrases, and checks draft identity and version before resume.
- [`maintidoc/database.py`](../../maintidoc/database.py) implements canonical hashes, approval tokens, context checks, stale-version rejection, idempotency, and audit records.
- [`tests/test_approval.py`](../../tests/test_approval.py) verifies zero writes on rejection, forgery/tamper/caller rejection, stale approval rejection, and concurrent idempotency.
- [`tests/test_graph.py`](../../tests/test_graph.py) verifies restart durability and that chat cannot approve.
- [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) documents the approval boundary and the demo's scope limits.

## Final justification

The workflow places a durable, inspectable human decision between AI drafting and an operational side effect. Binding approval to the exact content and context prevents substitution and stale approvals; server-side revalidation prevents the UI or model from bypassing the boundary. Idempotency makes retries safe, and the audit trail makes the final human decision attributable.
