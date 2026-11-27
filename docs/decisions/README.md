# MaintiDoc decision ledger

This directory records the major technical and governance choices in MaintiDoc. The records are retrospective: the choices predate the ledger, so their original decision dates were not captured. Each record separates human accountability from AI assistance and links the decision to evidence in the repository.

Because no contemporaneous decision minutes are present, the rejected alternatives and rationales are reconstructed from the accepted implementation, architecture notes, tests, and earlier prototype. They should be amended if the human decision-maker supplies a more authoritative history.

The human decision-maker is **Sayakoul Diyae eddine**, the repository owner and maintainer. If project governance assigns a different owner, update the `Human decision-maker` field rather than attributing approval to an AI system.

| ID | Decision | Status |
| --- | --- | --- |
| [ADR-001](ADR-001-rag-architecture.md) | Local multimodal RAG architecture | Accepted |
| [ADR-002](ADR-002-chunking.md) | Page-aware character chunking | Accepted |
| [ADR-003](ADR-003-embeddings.md) | BGE-M3 and CLIP embeddings | Accepted |
| [ADR-004](ADR-004-reranker.md) | RRF followed by a multilingual CrossEncoder | Accepted |
| [ADR-005](ADR-005-approval-flow.md) | Explicit, durable human approval before ticket creation | Accepted |
| [ADR-006](ADR-006-citation-validation.md) | Exact allowlist validation for documentary citations | Accepted |

## Record conventions

- **Recorded** is the ledger-entry date, not a claim about the original decision date.
- **AI contribution** describes assistance, analysis, or implementation support. It never transfers approval authority away from the named human.
- **Evidence** points to code, tests, or architecture documentation that implements or verifies the decision.
- Changes to an accepted choice should normally add a superseding record and update this index, preserving the earlier rationale.
