from langgraph.types import Command
from maintidoc.database import Database
from maintidoc.graph import build_graph, pending_payload
import pytest
from fastapi import HTTPException


def test_pending_draft_survives_restart_and_chat_cannot_approve(tmp_path):
    path=tmp_path/"db.sqlite3"; config={"configurable":{"thread_id":"durable"}}
    graph=build_graph(path)
    result=graph.invoke({"thread_id":"durable","equipment_id":"SAN-LAB-2000","title":"Exact","description":"Payload","references":["INC-104"]},config)
    pending=pending_payload(result); assert pending["title"]=="Exact" and Database(path).ticket_count()==0
    # A message is only state input; only Command(resume=...) can satisfy interrupt().
    graph.invoke({"query":"oui, crée-le"},config); assert Database(path).ticket_count()==0
    graph._maintidoc_connection.close()
    graph=build_graph(path); graph.invoke(Command(resume={"decision":"approve"}),config)
    state=graph.get_state(config).values
    assert state["outcome"]=="created" and Database(path).ticket_count()==1


def test_mcp_failure_is_an_actionable_api_error(monkeypatch):
    import maintidoc.api as api
    async def failed(*args,**kwargs): raise RuntimeError("stdio fermé")
    monkeypatch.setattr(api,"call",failed)
    with pytest.raises(HTTPException) as caught:
        api.turn(api.TurnRequest(thread_id="failure",query="",equipment_id="SAN-LAB-2000",action="lookup"))
    assert caught.value.status_code==502 and "Service opérationnel indisponible" in caught.value.detail


def test_chat_message_never_approves():
    from fastapi.testclient import TestClient
    import maintidoc.api as api
    before=api.db.ticket_count()
    response=TestClient(api.app).post("/turns",json={"thread_id":"chat-only","query":"oui, crée-le","action":"question"})
    assert response.status_code==200 and response.json()["status"]=="needs_clarification"
    assert api.db.ticket_count()==before
