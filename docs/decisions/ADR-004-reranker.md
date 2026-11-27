# ADR-004: RRF followed by a multilingual CrossEncoder

- **Status:** Accepted
- **Recorded:** 2026-11-27
- **Original decision date:** Not captured; this is a retrospective record
- **Human decision-maker:** Sayakoul Diyae eddine, repository owner and maintainer
- **AI contribution:** Codex summarized the implemented ranking stages and reconstructed their rationale. No evidence establishes that AI selected or approved the final model.

## Decision

Fuse text and image retrieval ranks with reciprocal rank fusion (RRF) grouped by `(document_id, physical page)`. Apply a small bounded lexical tie-break within each page. When production reranking is enabled, pass at most **24** fused candidates to **`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`** on CPU, then return the requested top results (six in the question-answering API).

## Alternatives rejected

- **Raw cosine scores across modalities:** rejected because scores from different encoders and vector spaces are not directly calibrated.
- **Vector rank or RRF alone:** rejected because a query-passage CrossEncoder can resolve relevance more precisely after inexpensive candidate generation.
- **Cross-encoding every indexed item:** rejected because it is too expensive for interactive CPU inference.
- **An LLM-based reranker:** rejected because it adds latency, nondeterminism, and competition for the local VLM's memory budget.
- **A larger CrossEncoder:** rejected for the demo target because the selected MiniLM model provides multilingual ranking within the constraints of an M1 machine with 8 GB RAM.

## Evidence

- [`maintidoc/retrieval.py`](../../maintidoc/retrieval.py) implements document/page RRF, the bounded lexical bonus, the 24-candidate cap, and CrossEncoder ordering.
- [`maintidoc/config.py`](../../maintidoc/config.py) defines the accepted reranker model.
- [`maintidoc/api.py`](../../maintidoc/api.py) requests six final evidence records for generation.
- [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) records the M1 8 GB constraint and the reason for the multilingual MiniLM selection.

## Final justification

RRF combines heterogeneous retrieval channels without pretending their similarity scores are comparable. The second-stage CrossEncoder improves semantic ordering where it matters, while the 24-candidate bound keeps latency and memory predictable on the target hardware. Page grouping also favors coherent evidence bundles and preserves document identity.
