# ADR-003: BGE-M3 and CLIP embeddings

- **Status:** Accepted
- **Recorded:** 2026-11-27
- **Original decision date:** Not captured; this is a retrospective record
- **Human decision-maker:** Sayakoul Diyae eddine, repository owner and maintainer
- **AI contribution:** Codex documented the model adapters and reconstructed their trade-offs from repository evidence. Model acceptance remains the human decision-maker's responsibility.

## Decision

Use **`BAAI/bge-m3`** on CPU for normalized 1,024-dimensional embeddings of text, tables, and OCR content. Use **`sentence-transformers/clip-ViT-B-32`** on CPU for normalized 512-dimensional image embeddings and text-to-image queries. Store the two vector types in separate cosine-distance Qdrant collections.

Retain the deterministic 64-dimensional `HashEmbedder` only as a lightweight offline/test substitute. Production index construction must explicitly instantiate BGE-M3 and CLIP.

## Alternatives rejected

- **One text model for text and images:** rejected because BGE-M3 does not provide the visual encoding required for extracted figures.
- **CLIP for all textual retrieval:** rejected because the dedicated multilingual text model is better aligned with French maintenance passages and tables.
- **Remote embedding APIs:** rejected for the local-first demo because they introduce data egress, credentials, latency, and network dependence.
- **The hash embedder in production:** rejected because it is a deterministic test double, not a semantic representation suitable for real retrieval.
- **A single collection with mixed dimensions:** rejected because Qdrant collections require a consistent vector shape and the encoders produce 1,024- and 512-dimensional vectors.

## Evidence

- [`maintidoc/config.py`](../../maintidoc/config.py) centralizes both accepted model identifiers.
- [`maintidoc/retrieval.py`](../../maintidoc/retrieval.py) defines the BGE-M3 and CLIP adapters, normalization, dimensions, cosine collections, and explicit `production_index` wiring.
- [`.env.example`](../../.env.example) exposes both models as deployment configuration.
- [`README.md`](../../README.md) states that the first production indexing run downloads BGE-M3 and CLIP and distinguishes lightweight indexing from production data.

## Final justification

The pair covers the two retrieval problems directly: multilingual technical language and visual figures. Normalized vectors with cosine distance provide consistent scoring within each modality, while separate collections respect their different dimensions. CPU execution and local model loading fit the privacy and portability goals of the demo.
