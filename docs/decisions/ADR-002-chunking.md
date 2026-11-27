# ADR-002: Page-aware character chunking

- **Status:** Accepted
- **Recorded:** 2026-11-27
- **Original decision date:** Not captured; this is a retrospective record
- **Human decision-maker:** Sayakoul Diyae eddine, repository owner and maintainer
- **AI contribution:** Codex reconstructed the rationale from the selected constants and surrounding code. No evidence establishes that AI made the original choice.

## Decision

Normalize extracted page text and split it into chunks of **1,200 characters** with **150 characters of overlap**. Prefer the last whitespace boundary in the latter half of the target window so words are not split unnecessarily. Keep each chunk within its physical PDF page and assign a stable evidence ID containing the page and chunk index.

Tables and extracted images remain atomic evidence records rather than being passed through the text splitter. OCR is opt-in when a page has no extractable text.

## Alternatives rejected

- **One chunk per complete page:** rejected because dense manual pages can exceed a useful retrieval or generation unit and can mix unrelated procedures.
- **No overlap:** rejected because facts and instructions that cross a chunk boundary would lose adjacent context.
- **A larger overlap:** rejected because it increases duplicate retrieval and index size without evidence that the local demo benefits.
- **Fixed cuts that split words:** rejected because whitespace-aware cuts preserve readability at negligible cost.
- **Tokenizer- or semantic-section-based chunking:** rejected for the current scope because it adds model/tokenizer coupling and complexity; the manual already provides a reliable page boundary used by citations.
- **Flattening tables and images into ordinary text chunks:** rejected because those evidence types require distinct metadata and, for images, a visual embedding path.

## Evidence

- [`maintidoc/ingestion.py`](../../maintidoc/ingestion.py) defines `split(text, size=1200, overlap=150)`, page-scoped IDs, atomic tables and images, and optional OCR.
- [`tests/test_rag.py`](../../tests/test_rag.py) uses page- and chunk-addressable evidence in persistent indexing and citation tests.
- [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) requires physical page and evidence identity to survive ingestion and retrieval.

## Final justification

The chosen window is small enough to retrieve a focused passage and large enough to retain procedural context, while the 12.5% overlap reduces boundary loss. Keeping chunks page-scoped makes every retrieved passage traceable to the physical page used in citation validation. The policy is deterministic, inexpensive, and independent of the generation model.
