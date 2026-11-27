from maintidoc.generation import DeterministicModel, validate_answer
from maintidoc.retrieval import PersistentIndex


def records(content="voyant orange",doc_hash="hash"):
    return [{"document_id":"doc","document_name":"m.pdf","document_hash":doc_hash,"evidence_id":"P001-TEXT-000","evidence_type":"text","page":1,"content":content,"figure":None,"image_path":None}]


def test_index_idempotent_changed_and_restart(tmp_path):
    doc={"document_id":"doc","document_name":"m.pdf","document_hash":"hash"}
    idx=PersistentIndex(tmp_path/"q"); idx.ingest(doc,records()); idx.ingest(doc,records()); assert idx.search("orange"); idx.close()
    idx=PersistentIndex(tmp_path/"q"); assert len(idx.search("orange"))==1
    changed={**doc,"document_hash":"new"}; idx.ingest(changed,records("batterie cache","new")); assert len(idx.search("batterie"))==1; idx.close()


def test_citations_and_photo_reaches_adapter():
    evidence=records(); model=DeterministicModel(); answer=model.answer("question",evidence,[b"photo"])
    assert model.received_image_count==1 and validate_answer(answer,evidence).status=="answered"
    answer.citations[0].page=99; assert validate_answer(answer,evidence).status=="needs_clarification"
