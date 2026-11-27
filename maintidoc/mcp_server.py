"""Serveur MCP stdio. Ne jamais écrire sur stdout hors protocole."""
from __future__ import annotations

import os
from mcp.server.fastmcp import FastMCP
from .config import settings
from .database import Database

mcp = FastMCP("maintidoc-maintenance", log_level="ERROR")


def db() -> Database:
    return Database(os.getenv("MAINTIDOC_DB_PATH", str(settings.db_path)))


@mcp.tool()
def get_equipment_history(equipment_id: str) -> list[dict]:
    """Retourne l'historique d'incidents d'un équipement connu."""
    return db().history(equipment_id)


@mcp.tool()
def get_open_tickets(equipment_id: str) -> list[dict]:
    """Retourne les tickets ouverts (fixtures explicitement fictives en démo)."""
    return db().open_tickets(equipment_id)


@mcp.tool()
def create_ticket(equipment_id: str, title: str, description: str, approval_token: str) -> dict:
    """Crée de façon idempotente un ticket après validation serveur de l'approbation."""
    secret = os.getenv("MAINTIDOC_MCP_CALLER_SECRET", "")
    return db().create_ticket(equipment_id, title, description, approval_token, secret)


if __name__ == "__main__":
    mcp.run(transport="stdio")
