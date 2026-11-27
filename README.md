# MaintiDoc

Démo locale française de RAG multimodal SAN avec FastAPI, Streamlit, LangGraph persistant et serveur MCP stdio. Le périmètre livré s'arrête au Ticket 4.

Guide complet pas à pas: [STARTUP.md](STARTUP.md).

## Démarrage propre

Prérequis: Python 3.11 à 3.13, Ollama et le modèle VLM choisi. Depuis la racine:

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
# Sur Python 3.11/3.12 seulement, pour l'entrée/sortie vocale:
uv pip install --python .venv/bin/python -r requirements-voice.txt
cp .env.example .env
ollama pull qwen3-vl:2b-instruct
.venv/bin/python -m scripts.index_manual
.venv/bin/uvicorn maintidoc.api:app --host 127.0.0.1 --port 8000
```

Dans un second terminal:

```bash
.venv/bin/streamlit run app.py
```

La première indexation télécharge BGE-M3, CLIP et le CrossEncoder multilingue `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`. Le VLM local par défaut est `qwen3-vl:2b-instruct`, avec un contexte de 8192 tokens. Pour un contrôle rapide sans téléchargement de modèles, utiliser `python -m scripts.index_manual --lightweight`; cette collection est isolée dans `data/qdrant-lightweight` et n'est pas interrogée par le backend de production.

Qdrant est utilisé ici en mode local embarqué: arrêter FastAPI avant une réindexation, car deux processus ne peuvent pas ouvrir simultanément `data/qdrant`. L'ordre propre est donc indexation, puis FastAPI, puis Streamlit.

Les chemins, URL et modèles sont centralisés dans `.env.example`. `data/` contient SQLite, checkpoints LangGraph, Qdrant, images et photos temporaires; il est exclu de Git. Pour repartir de zéro, arrêter les processus puis déplacer `data/` vers une sauvegarde et recréer `data/`.

## API et tests

Routes principales: `POST /turns` (question, lookup ou brouillon), `POST /reviews` (boutons uniquement), `POST /photos`, `GET /equipment/{id}`, `POST /clarifications`, et `GET /drafts/{id}/{version}`. Le MCP expose exactement `get_equipment_history`, `get_open_tickets` et `create_ticket`.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q maintidoc app.py scripts tests
```

## Script de démonstration français

1. Ouvrir « Équipement », rechercher `SAN-LAB-2000`, puis afficher les quatre interventions et le ticket ouvert marqué `[FICTION]`.
2. Ouvrir « Assistant », joindre éventuellement une photo, demander « Que signifie le voyant orange ? », puis contrôler les références PDF sous la réponse.
3. Dans la même conversation, ouvrir « Préparer un ticket », relire l'équipement, le titre et la description exacts, puis préparer le brouillon.
4. Constater qu'aucun ticket n'existe encore et que les tickets ouverts liés sont visibles.
5. Rejeter pour démontrer zéro écriture, ou cliquer explicitement « Approuver et créer » pour recevoir l'ID `TKT-*`.
6. Un texte tel que « oui, crée-le » envoyé comme question ne valide jamais un brouillon.

La conception détaillée et les garanties d'idempotence sont dans [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Les modèles, le nombre d'agents et les budgets de tokens sont décrits dans [docs/LLM_AND_AGENTS.md](docs/LLM_AND_AGENTS.md). Les choix majeurs, leur responsable humain, la contribution de l'IA et les alternatives écartées sont consignés dans le [registre de décisions](docs/decisions/README.md).

## Audit du prototype initial

Le fichier initial réalisait `parse_pdf`, indexation BGE/CLIP vers un Qdrant distant obligatoire, recherche séparée, fusion RRF par page, construction du contexte, appel Ollama et validation structurelle des citations. Il compilait, mais aucun paquet n'était installé sur la machine et il n'existait ni API, ni graphe, ni MCP, ni persistance locale d'approbation. La fonctionnalité vocale existante a été conservée dans la nouvelle interface; les modèles vocaux restent chargés paresseusement.
