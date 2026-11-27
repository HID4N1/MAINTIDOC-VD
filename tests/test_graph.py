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
    import json
    before=api.db.ticket_count()
    client=TestClient(api.app)
    payload={"thread_id":"chat-only","query":"oui, crée-le","action":"question"}
    response=client.post("/turns",json=payload)
    assert response.status_code==200 and response.json()["status"]=="needs_clarification"
    streamed=client.post("/turns/stream",json=payload)
    event=json.loads(streamed.text)
    assert event["type"]=="complete" and event["response"]["status"]=="needs_clarification"
    assert api.db.ticket_count()==before


def test_independent_equipment_reads_and_review_reconciliation():
    from fastapi.testclient import TestClient
    import maintidoc.api as api
    import uuid

    client=TestClient(api.app)
    history=client.get("/equipment/SAN-LAB-2000/history")
    tickets=client.get("/equipment/SAN-LAB-2000/open-tickets")
    assert history.status_code==200 and any(x["incident_id"]=="INC-117" for x in history.json()["history"])
    assert tickets.status_code==200 and tickets.json()["tickets"]
    assert client.get("/equipment/UNKNOWN/history").status_code==404

    thread=f"reconcile-{uuid.uuid4()}"
    pending=client.post("/turns",json={"thread_id":thread,"query":"","action":"prepare_ticket","equipment_id":"SAN-LAB-2000","title":"Test isolé","description":"Ne doit pas être créé"})
    review=pending.json()["review"]
    current=client.get(f"/threads/{thread}/review")
    assert current.status_code==200 and current.json()["review"]["draft_id"]==review["draft_id"]
    rejected=client.post("/reviews",json={"thread_id":thread,"draft_id":review["draft_id"],"version":review["version"],"decision":"reject"})
    assert rejected.json()["status"]=="rejected"
    assert client.get(f"/threads/{thread}/review").json()["status"]=="rejected"
