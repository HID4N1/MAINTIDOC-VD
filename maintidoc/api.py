from __future__ import annotations

import asyncio
import json
import secrets
import re
from functools import lru_cache
from pathlib import Path
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from langgraph.types import Command

from .config import settings
from .database import Database
from .graph import build_graph, pending_payload
from .mcp_client import call
from .generation import OllamaModel, validate_answer
from .retrieval import production_index
from .schemas import ReviewRequest, TurnRequest

app=FastAPI(title="MaintiDoc API",version="0.4.0")
db=Database(settings.db_path)
graph=build_graph(settings.db_path)


@lru_cache(maxsize=1)
def rag_index():
    return production_index(settings.qdrant_path)


def question_context(request: TurnRequest) -> tuple[list[dict], list[bytes], str]:
    evidence=rag_index().search(request.query,limit=6)
    images=[]
    for item in evidence:
        if item.get("image_path") and Path(item["image_path"]).exists():
            images.append(Path(item["image_path"]).read_bytes())
    images=images[:1]
    has_technician_photo=False
    if request.photo_path:
        candidate=settings.data_dir/"uploads"/Path(request.photo_path).name
        if candidate.exists():
            images.insert(0,candidate.read_bytes()); has_technician_photo=True
    model_query=request.query
    if has_technician_photo:
        model_query += "\nImportant: la première image jointe est la photo du technicien demandée; inspecte en priorité cette première image. Les éventuelles images suivantes sont seulement des figures du manuel."
    return evidence,images[:2],model_query


def generation_model() -> OllamaModel:
    return OllamaModel(
        settings.ollama_url,settings.vlm_model,settings.ollama_num_ctx,settings.ollama_num_predict,
        retry_num_predict=settings.ollama_retry_num_predict,
        timeout_seconds=settings.ollama_timeout_seconds,
        temperature=settings.llm_temperature,
        seed=settings.llm_seed,
        evidence_max_chars=settings.evidence_max_chars,
        evidence_total_chars=settings.evidence_total_chars,
        keep_alive=settings.ollama_keep_alive,
        think=settings.ollama_think,
    )


@app.post("/photos")
async def upload_photo(photo: UploadFile = File(...)):
    if photo.content_type not in {"image/jpeg","image/png","image/webp"}: raise HTTPException(415,"Format photo non pris en charge")
    data=await photo.read(10_000_001)
    if len(data)>10_000_000: raise HTTPException(413,"Photo trop volumineuse")
    suffix={"image/jpeg":".jpg","image/png":".png","image/webp":".webp"}[photo.content_type]
    path=settings.data_dir/"uploads"/f"{secrets.token_urlsafe(16)}{suffix}"; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(data)
    return {"image_reference":path.name}


@app.get("/health")
def health(): return {"status":"ok"}


@app.post("/turns")
def turn(request: TurnRequest):
    try:
        if request.action == "prepare_ticket":
            if not request.equipment_id or not request.title or not request.description:
                raise HTTPException(422,"equipment_id, title et description sont obligatoires; aucun identifiant n'est deviné")
            state={**request.model_dump(),"thread_id":request.thread_id,"references":[]}
            result=graph.invoke(state,{"configurable":{"thread_id":request.thread_id}})
            return {"status":"pending_review","review":pending_payload(result)}
        if request.action == "lookup":
            if not request.equipment_id: raise HTTPException(422,"equipment_id est obligatoire")
            history=asyncio.run(call("get_equipment_history",{"equipment_id":request.equipment_id},settings.db_path))
            tickets=asyncio.run(call("get_open_tickets",{"equipment_id":request.equipment_id},settings.db_path))
            return {"status":"answered","history":history,"open_tickets":tickets}
        # Une phrase de chat, même « oui », ne reprend jamais un brouillon.
        normalized=re.sub(r"[^a-zà-ÿ]+"," ",request.query.lower()).strip()
        if normalized in {"oui","oui crée le","oui cree le","crée le","cree le","approuve","approve"}:
            return {"status":"needs_clarification","answer":"Ce message ne peut pas approuver un brouillon. Utilisez le bouton d'approbation associé au contenu exact."}
        evidence,images,model_query=question_context(request)
        if not evidence: return {"status":"needs_clarification","answer":"Aucune preuve retrouvée. Précisez le symptôme ou indexez le manuel."}
        answer=validate_answer(generation_model().answer(model_query,evidence,images),evidence,request.query)
        return answer.model_dump()
    except HTTPException: raise
    except LookupError as exc: raise HTTPException(404,str(exc)) from exc
    except Exception as exc: raise HTTPException(502,f"Service opérationnel indisponible: {type(exc).__name__}: {exc}") from exc


@app.post("/turns/stream")
def turn_stream(request: TurnRequest):
    """NDJSON keeps transport incremental while the final event remains validated JSON."""
    def events():
        try:
            if request.action != "question":
                raise ValueError("Le flux est réservé aux questions documentaires")
            normalized=re.sub(r"[^a-zà-ÿ]+"," ",request.query.lower()).strip()
            if normalized in {"oui","oui crée le","oui cree le","crée le","cree le","approuve","approve"}:
                response={"status":"needs_clarification","answer":"Ce message ne peut pas approuver un brouillon. Utilisez le bouton d'approbation associé au contenu exact.","citations":[],"incident_ids":[],"uncertainties":[]}
                yield json.dumps({"type":"complete","response":response},ensure_ascii=False)+"\n"
                return
            evidence,images,model_query=question_context(request)
            if not evidence:
                response={"status":"needs_clarification","answer":"Aucune preuve retrouvée. Précisez le symptôme ou indexez le manuel.","citations":[],"incident_ids":[],"uncertainties":[]}
                yield json.dumps({"type":"complete","response":response},ensure_ascii=False)+"\n"
                return
            for event in generation_model().answer_events(model_query,evidence,images):
                if event["type"] == "complete":
                    answer=validate_answer(event["answer"],evidence,request.query)
                    payload={"type":"complete","response":answer.model_dump(),"metrics":event["metrics"]}
                else:
                    payload=event
                yield json.dumps(payload,ensure_ascii=False)+"\n"
        except GeneratorExit:
            return
        except Exception as exc:
            message=f"Flux interrompu avant la réponse complète ({type(exc).__name__}). Vous pouvez réessayer."
            yield json.dumps({"type":"error","message":message},ensure_ascii=False)+"\n"
    return StreamingResponse(
        events(),media_type="application/x-ndjson",
        headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"},
    )


@app.post("/reviews")
def review(request: ReviewRequest):
    try:
        before=graph.get_state({"configurable":{"thread_id":request.thread_id}}).values
        if before.get("draft_id") != request.draft_id or before.get("draft_version") != request.version or before.get("outcome") != "pending_review":
            raise HTTPException(409,"Décision périmée ou brouillon sans correspondance")
        result=graph.invoke(Command(resume={"decision":request.decision}),{"configurable":{"thread_id":request.thread_id}})
        state=graph.get_state({"configurable":{"thread_id":request.thread_id}}).values
        return {"status":state.get("outcome"),"ticket":state.get("operational_context",{}).get("ticket")}
    except HTTPException: raise
    except PermissionError as exc: raise HTTPException(409,str(exc)) from exc
    except Exception as exc: raise HTTPException(502,f"Échec de reprise: {type(exc).__name__}: {exc}") from exc


@app.get("/drafts/{draft_id}/{version}")
def get_draft(draft_id: str,version: int):
    try: return db.get_draft(draft_id,version)
    except LookupError as exc: raise HTTPException(404,str(exc)) from exc


@app.get("/equipment/{equipment_id}")
def operational_lookup(equipment_id: str):
    return turn(TurnRequest(thread_id="lookup",query="",equipment_id=equipment_id,action="lookup"))


@app.get("/equipment/{equipment_id}/history")
def equipment_history(equipment_id: str):
    try:
        db.history(equipment_id)  # Map a known domain miss to 404 before the MCP boundary.
        return {"history": asyncio.run(call("get_equipment_history", {"equipment_id": equipment_id}, settings.db_path))}
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, "Service de maintenance indisponible") from exc


@app.get("/equipment/{equipment_id}/open-tickets")
def equipment_open_tickets(equipment_id: str):
    try:
        db.history(equipment_id)
        return {"tickets": asyncio.run(call("get_open_tickets", {"equipment_id": equipment_id}, settings.db_path))}
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, "Service de maintenance indisponible") from exc


@app.get("/threads/{thread_id}/review")
def thread_review(thread_id: str):
    """Reconcile a lost approval response without starting another operation."""
    state = graph.get_state({"configurable": {"thread_id": thread_id}}).values
    if not state or not state.get("draft_id"):
        raise HTTPException(404, "Aucun brouillon pour cette conversation")
    status = state.get("outcome")
    payload = {"status": status, "ticket": state.get("operational_context", {}).get("ticket")}
    if status == "pending_review":
        draft = db.get_draft(state["draft_id"], state["draft_version"])
        payload["review"] = {
            "draft_id": draft["draft_id"], "version": draft["version"],
            "equipment_id": draft["equipment_id"], "title": draft["title"],
            "description": draft["description"], "references": draft["references"],
            "open_tickets": state.get("operational_context", {}).get("open_tickets", []),
        }
    return payload


@app.post("/clarifications")
def clarification(request: TurnRequest):
    return turn(request.model_copy(update={"action":"question"}))
