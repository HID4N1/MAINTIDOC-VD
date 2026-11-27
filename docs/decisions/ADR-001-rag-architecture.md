# ADR-001: Local multimodal RAG architecture

- **Status:** Accepted
- **Recorded:** 2026-11-27
- **Original decision date:** Not captured; this is a retrospective record
- **Human decision-maker:** Sayakoul Diyae eddine, repository owner and maintainer
- **AI contribution:** Codex reconstructed this record from repository evidence and organized the components and trade-offs. No evidence establishes that AI approved or made the original choice.

## Decision

Use a local, multimodal retrieval-augmented generation pipeline. Extract text, tables, and images from the PDF; persist text/table evidence and image evidence in separate local Qdrant collections; retrieve both modalities; fuse results by document and physical page; rerank a bounded candidate set; and send the selected evidence and at most two images to a local Ollama vision-language model.

FastAPI is the sole application backend. Streamlit is a client, LangGraph owns durable workflow state, and operational reads and ticket creation cross an MCP stdio boundary. SQLite stores application, audit, and checkpoint state.

## Alternatives rejected

- **Text-only RAG:** rejected because diagrams and equipment photos are first-class evidence in the maintenance use case.
- **One shared vector space for every modality:** rejected because BGE-M3 and CLIP have different dimensions and retrieval strengths; separate collections preserve modality-specific encoding.
- **A monolithic Streamlit application with direct side effects:** rejected because it mixes UI, retrieval, workflow state, and privileged operations, making the approval boundary harder to enforce and test.
- **A mandatory hosted Qdrant service:** rejected for the delivered demo because it adds credentials and network availability to a local-first workflow. The earlier prototype required a cluster URL and API key; the accepted design embeds Qdrant locally.
- **Sending the entire manual to the model:** rejected because it increases context cost and weakens evidence traceability.

## Evidence

- [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) describes the two collections, page-level fusion, bounded reranking, FastAPI boundary, LangGraph persistence, and MCP transport.
- [`maintidoc/ingestion.py`](../../maintidoc/ingestion.py) extracts stable text, table, and image evidence from physical PDF pages.
- [`maintidoc/retrieval.py`](../../maintidoc/retrieval.py) implements the local Qdrant collections, dual retrieval, RRF fusion, and reranking.
- [`maintidoc/api.py`](../../maintidoc/api.py) coordinates retrieval, technician photos, documentary figures, and local VLM generation.
- [`tests/test_rag.py`](../../tests/test_rag.py) verifies persistent, idempotent indexing and multimodal input delivery.

## Final justification

The architecture matches the evidence types in SAN maintenance while remaining runnable on the target local demonstration machine. Component boundaries make retrieval, generation, approval, and operational actions independently testable. Local storage and inference also avoid making the core demo dependent on external credentials or network services.
