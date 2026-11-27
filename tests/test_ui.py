import httpx
from streamlit.testing.v1 import AppTest


def response(url: str, payload: dict) -> httpx.Response:
    return httpx.Response(200, json=payload, request=httpx.Request("POST", url))


def test_completed_turn_is_not_replayed_when_switching_views(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs.get("json")))
        return response(url, {
            "status": "answered",
            "answer": "Le voyant demande une vérification.",
            "citations": [{"document_id": "manuel-san.pdf", "evidence_id": "FIG-4", "page": 12}],
            "incident_ids": [],
            "uncertainties": [],
        })

    monkeypatch.setattr(httpx, "post", fake_post)
    app = AppTest.from_file("app.py").run(timeout=10)
    app.button(key="example-0").click().run(timeout=10)

    assert len([url for url, _ in calls if url.endswith("/turns")]) == 1
    assert app.session_state.messages[1]["answer"] == "Le voyant demande une vérification."
    assert any("manuel-san.pdf · page 12 · FIG-4" in item.value for item in app.caption)

    app.radio[0].set_value("Équipement").run(timeout=10)
    app.radio[0].set_value("Assistant").run(timeout=10)

    assert len([url for url, _ in calls if url.endswith("/turns")]) == 1
    assert len(app.session_state.messages) == 2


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
