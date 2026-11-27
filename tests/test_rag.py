from maintidoc.generation import DeterministicModel, OllamaModel, partial_json_string, validate_answer
from maintidoc.schemas import Answer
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


def test_answered_response_requires_a_citation():
    answer=Answer(status="answered",answer="Réponse sans preuve")
    assert validate_answer(answer,records()).status=="needs_clarification"


def test_evidence_budget_is_bounded():
    model=OllamaModel("local","test",num_ctx=2048,num_predict=512,evidence_max_chars=100,evidence_total_chars=150)
    packed=model._compact_evidence(records("a"*500)+records("b"*500),512)
    assert sum(len(item["content"]) for item in packed)<=150


def test_invalid_json_is_retried_once_with_larger_output_budget():
    calls=[]
    class Result:
        done_reason="stop"
        def __init__(self,content): self.message=type("Message",(),{"content":content})()
    class Client:
        def chat(self,**kwargs):
            calls.append(kwargs["options"]["num_predict"])
            if len(calls)==1: return Result('{"status":"answered"')
            return Result(Answer(status="answered",answer="OK",citations=[{"document_id":"doc","evidence_id":"P001-TEXT-000","page":1}]).model_dump_json())
    model=OllamaModel("local","test",num_predict=256,retry_num_predict=512,client_factory=lambda **_:Client())
    assert model.answer("question",records(),[]).answer=="OK"
    assert calls==[256,512]


def test_stream_exposes_only_answer_then_parsed_json_and_runtime_options():
    payload=Answer(status="answered",answer="Vérifier l’allée \\ B03.",citations=[{"document_id":"doc","evidence_id":"P001-TEXT-000","page":1}]).model_dump_json()
    calls=[]
    class Chunk:
        done_reason="stop"
        total_duration=10; load_duration=2; prompt_eval_count=8
        prompt_eval_duration=3; eval_count=4; eval_duration=5
        def __init__(self,content): self.message=type("Message",(),{"content":content})()
    class Client:
        def chat(self,**kwargs):
            calls.append(kwargs)
            return iter([Chunk(payload[:40]),Chunk(payload[40:])])
    model=OllamaModel("local","test",client_factory=lambda **_:Client(),keep_alive="5m",think=False)
    events=list(model.answer_events("question",records(),[]))

    assert events[-1]["type"]=="complete" and events[-1]["answer"].answer=="Vérifier l’allée \\ B03."
    assert any(event["type"]=="answer" for event in events)
    assert calls[0]["stream"] is True and calls[0]["keep_alive"]=="5m" and calls[0]["think"] is False


def test_partial_json_string_waits_for_complete_escape():
    assert partial_json_string('{"answer":"all\\u00',"answer")=="all"
    assert partial_json_string('{"answer":"all\\u00e9e"}',"answer")=="allée"


def test_orange_ambiguity_across_chunks_keeps_a_valid_pdf_source():
    evidence=[]
    for index,code in enumerate(("AL-01","AL-02","AL-04"),1):
        item=records(f"Voyant orange {code}")[0]
        item.update(evidence_id=f"P00{index}-TEXT-000",page=index,document_name="manuel-san.pdf")
        evidence.append(item)
    raw=Answer(status="needs_clarification",answer="Quel code ?")
    answer=validate_answer(raw,evidence,"Que signifie le voyant orange ?")
    assert answer.citations[0].document_name=="manuel-san.pdf"
    assert answer.citations[0].page==1


def test_orange_safe_clarification_precedes_uncited_model_output():
    evidence=records("AL-01 Orange chemin dégradé")
    evidence[0]["document_name"]="manuel-san.pdf"
    raw=Answer(status="answered",answer="Sortie modèle non sourcée")
    answer=validate_answer(raw,evidence,"Que signifie le voyant orange ?")
    assert answer.status=="needs_clarification" and answer.citations[0].page==1
