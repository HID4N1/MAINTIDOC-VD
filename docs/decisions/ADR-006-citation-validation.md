# ADR-006: Exact allowlist validation for documentary citations

- **Status:** Accepted
- **Recorded:** 2026-11-27
- **Original decision date:** Not captured; this is a retrospective record
- **Human decision-maker:** Sayakoul Diyae eddine, repository owner and maintainer
- **AI contribution:** The AI generates a structured answer and proposes citations from supplied evidence. Deterministic application code validates those citations; AI assistance implemented and documented the guard, but cannot waive it.

## Decision

Require every documentary citation to match an exact retrieved-evidence triplet:

`(document_id, evidence_id, physical page)`

The generation prompt supplies the explicit citation allowlist, and Pydantic constrains the answer shape. After generation, deterministic code validates every citation against the evidence actually retrieved for that request. If any citation is outside the allowlist, replace the generated response with `needs_clarification` and a citation-rejection uncertainty rather than returning a partially trusted answer.

Keep operational incident identifiers in the separate `incident_ids` field; they are not documentary citations. A validated citation proves provenance membership, not that the answer's prose is logically entailed by the source.

## Alternatives rejected

- **Prompt instructions alone:** rejected because a model can still invent or alter identifiers.
- **Validating only the page number:** rejected because page numbers collide across documents and do not identify a specific evidence record.
- **Validating document and page without `evidence_id`:** rejected because multiple chunks, tables, and images can exist on one page.
- **Silently dropping invalid citations:** rejected because it could leave unsupported prose appearing valid.
- **Using source text or filenames as citation identity:** rejected because content and filenames are less stable and precise than explicit document/evidence identifiers.
- **Mixing operational incident IDs with PDF evidence:** rejected because the two sources have different provenance and validation paths.

## Evidence

- [`maintidoc/schemas.py`](../../maintidoc/schemas.py) defines structured citations and keeps incident IDs separate.
- [`maintidoc/generation.py`](../../maintidoc/generation.py) sends the allowlist to the model and deterministically converts an invalid result to `needs_clarification`.
- [`maintidoc/retrieval.py`](../../maintidoc/retrieval.py) also exposes the exact-triplet membership check used by retrieval-level callers.
- [`maintidoc/ingestion.py`](../../maintidoc/ingestion.py) creates stable document IDs, version hashes, physical page numbers, and type-specific evidence IDs.
- [`tests/test_rag.py`](../../tests/test_rag.py) changes an otherwise valid citation to page 99 and verifies that validation rejects it.
- [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) states that only retrieved citation triplets are accepted.

## Final justification

Exact triplet validation closes the gap between “the model was told to cite” and “the returned citation was actually available to the model in this request.” Failing closed avoids presenting unverifiable provenance as fact. The scheme remains stable across document versions and distinguishes multiple evidence objects on the same physical page.
