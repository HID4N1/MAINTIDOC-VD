from concurrent.futures import ThreadPoolExecutor
import pytest
from maintidoc.database import Database
from maintidoc.mcp_client import call, discover


@pytest.mark.asyncio
async def test_real_stdio_discovery_and_reads(tmp_path):
    path=tmp_path/"db.sqlite3"; Database(path)
    assert await discover(path) == ["get_equipment_history","get_open_tickets","create_ticket"]
    history=await call("get_equipment_history",{"equipment_id":"SAN-LAB-2000"},path)
    tickets=await call("get_open_tickets",{"equipment_id":"SAN-LAB-2000"},path)
    assert {x["incident_id"] for x in history} == {"INC-104","INC-117","INC-125","INC-130"}
    assert tickets[0]["fictional"] == 1


def approved(db,thread="thread-1",title="Titre",description="Description"):
    draft=db.create_draft(thread,"local-demo-actor","SAN-LAB-2000",title,description,["INC-104"])
    return draft,db.decide(draft["draft_id"],1,thread,"local-demo-actor","approve")


def test_zero_write_reject_forgery_tamper_actor_thread_and_idempotency(tmp_path):
    db=Database(tmp_path/"db.sqlite3")
    draft=db.create_draft("t","local-demo-actor","SAN-LAB-2000","A","B",[])
    assert db.ticket_count()==0
    db.decide(draft["draft_id"],1,"t","local-demo-actor","reject"); assert db.ticket_count()==0
    _,token=approved(db)
    with pytest.raises(PermissionError): db.create_ticket("SAN-LAB-2000","modifié","Description",token,db.meta("caller_secret"))
    with pytest.raises(PermissionError): db.create_ticket("SAN-LAB-2000","Titre","Description","forged",db.meta("caller_secret"))
    with pytest.raises(PermissionError): db.create_ticket("SAN-LAB-2000","Titre","Description",token,"wrong-caller")
    result=db.create_ticket("SAN-LAB-2000","Titre","Description",token,db.meta("caller_secret"))
    replay=db.create_ticket("SAN-LAB-2000","Titre","Description",token,db.meta("caller_secret"))
    assert result["ticket_id"]==replay["ticket_id"] and replay["replayed"] and db.ticket_count()==1
    other=db.create_draft("x","local-demo-actor","SAN-LAB-2000","X","Y",[])
    with pytest.raises(PermissionError): db.decide(other["draft_id"],1,"wrong","local-demo-actor","approve")
    with pytest.raises(PermissionError): db.decide(other["draft_id"],1,"x","wrong","approve")
    stale,stale_token=approved(db,thread="stale",title="ancien",description="contenu")
    revised=db.revise_draft(stale["draft_id"],1,"local-demo-actor","nouveau","contenu")
    assert revised["version"]==2
    with pytest.raises(PermissionError): db.create_ticket("SAN-LAB-2000","ancien","contenu",stale_token,db.meta("caller_secret"))


def test_concurrent_replay_one_ticket(tmp_path):
    db=Database(tmp_path/"db.sqlite3"); _,token=approved(db); args=("SAN-LAB-2000","Titre","Description",token,db.meta("caller_secret"))
    with ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(lambda _: db.create_ticket(*args),range(8)))
    assert len({x["ticket_id"] for x in results})==1 and db.ticket_count()==1
