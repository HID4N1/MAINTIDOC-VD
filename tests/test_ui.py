import httpx
import json
from contextlib import contextmanager
from streamlit.testing.v1 import AppTest


def response(url: str, payload: dict) -> httpx.Response:
    return httpx.Response(200, json=payload, request=httpx.Request("POST", url))


@contextmanager
def streamed(method: str, url: str, body: str):
    yield httpx.Response(200,text=body,request=httpx.Request(method,url))


def test_completed_turn_is_not_replayed_when_switching_views(monkeypatch):
    calls = []

    def fake_stream(method, url, **kwargs):
        calls.append((url, kwargs.get("json")))
        payload={
            "status": "answered",
            "answer": "Le voyant demande une vérification.",
            "citations": [{"document_id": "manuel-san.pdf", "evidence_id": "FIG-4", "page": 12}],
            "incident_ids": [],
            "uncertainties": [],
        }
        body=(json.dumps({"type":"answer","answer":"Le voyant"})+"\n"+
              json.dumps({"type":"complete","response":payload,"metrics":{"eval_count":12}})+"\n")
        return streamed(method,url,body)

    monkeypatch.setattr(httpx, "stream", fake_stream)
    app = AppTest.from_file("app.py").run(timeout=10)
    app.button(key="example-0").click().run(timeout=10)

    assert len([url for url, _ in calls if url.endswith("/turns/stream")]) == 1
    assert app.session_state.messages[1]["answer"] == "Le voyant demande une vérification."
    assert any("manuel-san.pdf · page 12 · FIG-4" in item.value for item in app.caption)

    app.radio[0].set_value("Équipement").run(timeout=10)
    app.radio[0].set_value("Assistant").run(timeout=10)

    assert len([url for url, _ in calls if url.endswith("/turns/stream")]) == 1
    assert len(app.session_state.messages) == 2


def test_interrupted_answer_stream_is_explicit_and_not_saved(monkeypatch):
    def fake_stream(method, url, **kwargs):
        body=json.dumps({"type":"answer","answer":"Début sans fin"})+"\n"
        return streamed(method,url,body)

    monkeypatch.setattr(httpx,"stream",fake_stream)
    app=AppTest.from_file("app.py").run(timeout=10)
    app.button(key="example-0").click().run(timeout=10)

    assert app.session_state.messages == []
    assert any("Réponse interrompue" in item.value for item in app.error)


def test_new_conversation_clears_sensitive_turn_state():
    app = AppTest.from_file("app.py").run(timeout=10)
    old_thread = app.session_state.thread_id
    app.session_state.messages = [{"role": "user", "text": "ancienne", "photo": {"bytes": b"x"}}]
    app.session_state.draft = {"draft_id": "old"}
    app.session_state.ticket_outcome = {"status": "created"}
    next(button for button in app.button if button.label == "Nouvelle conversation").click().run(timeout=10)

    assert app.session_state.thread_id != old_thread
    assert app.session_state.messages == []
    assert app.session_state.draft is None
    assert app.session_state.ticket_outcome is None
    assert app.session_state.photo_generation == 1


def test_equipment_and_pending_review_presentation(monkeypatch):
    def fake_get(url, **kwargs):
        request = httpx.Request("GET", url)
        if url.endswith("/history"):
            return httpx.Response(200, json={"history": [{
                "incident_id": "INC-117", "occurred_at": "2026-10-02",
                "summary": "Disque B03 — Pré-alerte",
            }]}, request=request)
        if url.endswith("/open-tickets"):
            return httpx.Response(200, json={"tickets": [{
                "ticket_id": "DEMO-OPEN-001", "title": "Surveillance batterie", "status": "ouvert",
            }]}, request=request)
        return httpx.Response(200, json={"status": "ok"}, request=request)

    monkeypatch.setattr(httpx, "get", fake_get)
    app = AppTest.from_file("app.py").run(timeout=10)
    app.radio[0].set_value("Équipement").run(timeout=10)
    next(field for field in app.text_input if field.label == "Identifiant équipement").set_value("SAN-LAB-2000")
    next(button for button in app.button if button.label == "Rechercher").click().run(timeout=10)

    assert {"SAN-LAB-2000", "DEMO-OPEN-001", "INC-117"} <= {item.value for item in app.code}
    assert [item.value for item in app.subheader] == ["Tickets ouverts", "Historique des interventions"]

    app.radio[0].set_value("Assistant").run(timeout=10)
    app.session_state.draft = {
        "draft_id": "draft-1", "version": 1, "equipment_id": "SAN-LAB-2000",
        "title": "Alerte contrôleur", "description": "Description complète du diagnostic.",
        "references": ["P005-TEXT-000"], "open_tickets": [],
    }
    app.run(timeout=10)

    assert "Ticket à valider" in [item.value for item in app.subheader]
    assert any(button.label == "Approuver et créer le ticket" for button in app.button)
    assert any(button.label == "Rejeter le brouillon" for button in app.button)


def test_composer_accessories_never_submit_and_send_once(monkeypatch):
    calls = []

    def fake_stream(method,url,**kwargs):
        calls.append(url)
        payload={
            "status": "answered", "answer": "Réponse vérifiée.",
            "citations": [{"document_id": "manuel", "evidence_id": "P005", "page": 5}],
            "incident_ids": [], "uncertainties": [],
        }
        body=json.dumps({"type":"complete","response":payload})+"\n"
        return streamed(method,url,body)

    monkeypatch.setattr(httpx, "stream", fake_stream)
    app = AppTest.from_file("app.py").run(timeout=10)
    app.button(key="open-photo").click().run(timeout=10)
    app.button(key="toggle-dictation").click().run(timeout=10)
    assert calls == []

    next(area for area in app.text_area if area.label == "Votre question").set_value("Question de contrôle")
    next(button for button in app.button if button.label == "Envoyer").click().run(timeout=10)
    app.run(timeout=10)

    assert len([url for url in calls if url.endswith("/turns/stream")]) == 1
    assert len(app.session_state.messages) == 2
