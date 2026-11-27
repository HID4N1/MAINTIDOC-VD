from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.init()

    @contextmanager
    def connect(self):
        con = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA busy_timeout=30000")
        try:
            yield con
        finally:
            con.close()

    def init(self):
        with self.connect() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS history(incident_id TEXT PRIMARY KEY, equipment_id TEXT NOT NULL, summary TEXT NOT NULL, occurred_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS open_tickets(ticket_id TEXT PRIMARY KEY, equipment_id TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL, fictional INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS drafts(draft_id TEXT NOT NULL, version INTEGER NOT NULL, thread_id TEXT NOT NULL, actor TEXT NOT NULL, equipment_id TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL, references_json TEXT NOT NULL, payload_hash TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(draft_id,version));
            CREATE TABLE IF NOT EXISTS approvals(token_hash TEXT PRIMARY KEY, draft_id TEXT NOT NULL, version INTEGER NOT NULL, thread_id TEXT NOT NULL, actor TEXT NOT NULL, payload_hash TEXT NOT NULL, decision TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tickets(ticket_id TEXT PRIMARY KEY, operation_key TEXT NOT NULL UNIQUE, equipment_id TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, draft_id TEXT, version INTEGER, actor TEXT, decision TEXT, timestamp TEXT NOT NULL, outcome TEXT, ticket_id TEXT);
            """)
            for k in ("caller_secret",):
                c.execute("INSERT OR IGNORE INTO meta VALUES(?,?)", (k, secrets.token_urlsafe(32)))
            incidents = [
                ("INC-104", "SAN-LAB-2000", "Fabric A — Perte temporaire de chemin HBA1; surveillance.", "2026-09-18"),
                ("INC-117", "SAN-LAB-2000", "Disque B03 — Pré-alerte; examen du groupe de protection.", "2026-10-02"),
                ("INC-125", "SAN-LAB-2000", "Volume VOL-DB — Capacité à 88 %; analyse de tendance.", "2026-10-20"),
                ("INC-130", "SAN-LAB-2000", "Contrôleur B — Événement non reproductible; suivi.", "2026-10-25"),
            ]
            c.executemany("INSERT INTO history VALUES(?,?,?,?) ON CONFLICT(incident_id) DO UPDATE SET equipment_id=excluded.equipment_id,summary=excluded.summary,occurred_at=excluded.occurred_at", incidents)
            c.execute("INSERT OR IGNORE INTO open_tickets VALUES(?,?,?,?,1)", ("DEMO-OPEN-001", "SAN-LAB-2000", "[FICTION] Surveillance batterie", "Fixture fictive: suivi préventif de la batterie cache."))

    def meta(self, key: str) -> str:
        with self.connect() as c:
            row = c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
            return row[0]

    @staticmethod
    def canonical_hash(equipment_id: str, title: str, description: str) -> str:
        raw = json.dumps({"equipment_id": equipment_id, "title": title, "description": description}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(raw.encode()).hexdigest()

    def history(self, equipment_id: str) -> list[dict]:
        with self.connect() as c:
            known = c.execute("SELECT 1 FROM history WHERE equipment_id=? UNION SELECT 1 FROM open_tickets WHERE equipment_id=?", (equipment_id, equipment_id)).fetchone()
            if not known: raise LookupError(f"Équipement inconnu: {equipment_id}")
            return [dict(x) for x in c.execute("SELECT * FROM history WHERE equipment_id=? ORDER BY occurred_at", (equipment_id,))]

    def open_tickets(self, equipment_id: str) -> list[dict]:
        self.history(equipment_id)
        with self.connect() as c:
            return [dict(x) for x in c.execute("SELECT * FROM open_tickets WHERE equipment_id=?", (equipment_id,))]

    def create_draft(self, thread_id: str, actor: str, equipment_id: str, title: str, description: str, references: list[str]) -> dict:
        if not equipment_id: raise ValueError("equipment_id est obligatoire")
        self.history(equipment_id)
        draft_id = secrets.token_urlsafe(12)
        payload_hash = self.canonical_hash(equipment_id, title, description)
        with self.connect() as c:
            c.execute("INSERT INTO drafts VALUES(?,?,?,?,?,?,?,?,?,?,?)", (draft_id,1,thread_id,actor,equipment_id,title,description,json.dumps(references),payload_hash,"pending",now()))
        return self.get_draft(draft_id, 1)

    def get_draft(self, draft_id: str, version: int) -> dict:
        with self.connect() as c:
            row = c.execute("SELECT * FROM drafts WHERE draft_id=? AND version=?", (draft_id,version)).fetchone()
            if not row: raise LookupError("Brouillon introuvable")
            result=dict(row); result["references"]=json.loads(result.pop("references_json")); return result

    def revise_draft(self, draft_id: str, version: int, actor: str, title: str, description: str) -> dict:
        old=self.get_draft(draft_id,version)
        if old["actor"] != actor: raise PermissionError("Acteur incorrect")
        new_version=version+1; payload_hash=self.canonical_hash(old["equipment_id"],title,description)
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            latest=c.execute("SELECT max(version) FROM drafts WHERE draft_id=?",(draft_id,)).fetchone()[0]
            if latest != version: c.rollback(); raise PermissionError("Version périmée")
            c.execute("UPDATE drafts SET status='superseded' WHERE draft_id=? AND version=?",(draft_id,version))
            c.execute("INSERT INTO drafts VALUES(?,?,?,?,?,?,?,?,?,?,?)",(draft_id,new_version,old["thread_id"],actor,old["equipment_id"],title,description,json.dumps(old["references"]),payload_hash,"pending",now())); c.commit()
        return self.get_draft(draft_id,new_version)

    def decide(self, draft_id: str, version: int, thread_id: str, actor: str, decision: str) -> str | None:
        draft=self.get_draft(draft_id,version)
        if draft["thread_id"] != thread_id or draft["actor"] != actor or draft["status"] != "pending": raise PermissionError("Décision périmée ou contexte incorrect")
        token=secrets.token_urlsafe(32) if decision == "approve" else None
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("UPDATE drafts SET status=? WHERE draft_id=? AND version=? AND status='pending'", ("approved" if token else "rejected",draft_id,version))
            if c.total_changes != 1: c.rollback(); raise PermissionError("Brouillon déjà décidé")
            if token:
                c.execute("INSERT INTO approvals VALUES(?,?,?,?,?,?,?,?,?)", (hashlib.sha256(token.encode()).hexdigest(),draft_id,version,thread_id,actor,draft["payload_hash"],decision,0,now()))
            c.execute("INSERT INTO audit(draft_id,version,actor,decision,timestamp,outcome) VALUES(?,?,?,?,?,?)",(draft_id,version,actor,decision,now(),"approved" if token else "rejected")); c.commit()
        return token

    def create_ticket(self, equipment_id: str, title: str, description: str, token: str, caller_secret: str) -> dict:
        if not secrets.compare_digest(caller_secret, self.meta("caller_secret")): raise PermissionError("Appelant MCP non fiable")
        token_hash=hashlib.sha256(token.encode()).hexdigest(); payload_hash=self.canonical_hash(equipment_id,title,description)
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            approval=c.execute("SELECT * FROM approvals WHERE token_hash=?",(token_hash,)).fetchone()
            if not approval or approval["decision"]!="approve" or approval["payload_hash"]!=payload_hash: c.rollback(); raise PermissionError("Approbation invalide ou contenu modifié")
            current=c.execute("SELECT * FROM drafts WHERE draft_id=? ORDER BY version DESC LIMIT 1",(approval["draft_id"],)).fetchone()
            if (not current or current["version"] != approval["version"] or current["status"] != "approved"
                    or current["actor"] != approval["actor"] or current["thread_id"] != approval["thread_id"]
                    or current["payload_hash"] != approval["payload_hash"]):
                c.rollback(); raise PermissionError("Approbation périmée ou contexte incohérent")
            operation_key=hashlib.sha256(f'{approval["draft_id"]}:{approval["version"]}'.encode()).hexdigest()
            existing=c.execute("SELECT * FROM tickets WHERE operation_key=?",(operation_key,)).fetchone()
            if existing: c.commit(); return {**dict(existing),"replayed":True}
            ticket_id=f"TKT-{secrets.token_hex(4).upper()}"
            c.execute("INSERT INTO tickets VALUES(?,?,?,?,?,?)",(ticket_id,operation_key,equipment_id,title,description,now()))
            c.execute("UPDATE approvals SET used=1 WHERE token_hash=?",(token_hash,))
            c.execute("UPDATE audit SET outcome='created',ticket_id=? WHERE draft_id=? AND version=? AND decision='approve'",(ticket_id,approval["draft_id"],approval["version"])); c.commit()
            return {"ticket_id":ticket_id,"equipment_id":equipment_id,"title":title,"description":description,"replayed":False}

    def ticket_count(self) -> int:
        with self.connect() as c: return c.execute("SELECT count(*) FROM tickets").fetchone()[0]
