from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path
from typing import Literal

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from .config import settings
from .database import Database
from .mcp_client import call
from .schemas import GraphState


def build_graph(db_path: Path | str):
    database=Database(db_path)

    def prepare(state: GraphState):
        draft=database.create_draft(state["thread_id"],settings.actor,state.get("equipment_id") or "",state["title"],state["description"],state.get("references",[]))
        operational=asyncio.run(call("get_open_tickets",{"equipment_id":draft["equipment_id"]},db_path))
        return {"draft_id":draft["draft_id"],"draft_version":1,"operational_context":{"open_tickets":operational},"outcome":"pending_review"}

    def review(state: GraphState):
        decision=interrupt({"draft_id":state["draft_id"],"version":state["draft_version"],"equipment_id":state["equipment_id"],"title":state["title"],"description":state["description"],"references":state.get("references",[]),"open_tickets":state.get("operational_context",{}).get("open_tickets",[])})
        token=database.decide(state["draft_id"],state["draft_version"],state["thread_id"],settings.actor,decision["decision"])
        if not token: return {"outcome":"rejected"}
        draft=database.get_draft(state["draft_id"],state["draft_version"])
        ticket=asyncio.run(call("create_ticket",{"equipment_id":draft["equipment_id"],"title":draft["title"],"description":draft["description"],"approval_token":token},db_path))
        return {"outcome":"created","operational_context":{**state.get("operational_context",{}),"ticket":ticket}}

    builder=StateGraph(GraphState)
    builder.add_node("prepare_draft",prepare); builder.add_node("human_review",review)
    builder.add_edge(START,"prepare_draft"); builder.add_edge("prepare_draft","human_review"); builder.add_edge("human_review",END)
    connection=sqlite3.connect(db_path,check_same_thread=False)
    checkpointer=SqliteSaver(connection); checkpointer.setup()
    graph=builder.compile(checkpointer=checkpointer)
    graph._maintidoc_connection=connection
    return graph


def pending_payload(result: dict) -> dict | None:
    interrupts=result.get("__interrupt__",())
    return interrupts[0].value if interrupts else None
