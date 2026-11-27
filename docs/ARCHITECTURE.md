# Architecture MaintiDoc — périmètre Tickets 1 à 4

Le manuel est extrait par `maintidoc.ingestion`, avec identité stable de document, SHA-256 de version, page PDF physique, type et ID de preuve. Les images originales restent dans `data/images`. `maintidoc.retrieval` persiste deux collections Qdrant locales: BGE-M3 pour texte/table/OCR et CLIP pour les images. La fusion RRF est faite par `(document_id, page)`, puis un nombre borné de candidats passe dans le CrossEncoder multilingue `mmarco-mMiniLMv2-L12-H384-v1`, choisi pour tenir sur la machine de démonstration M1 8 Go.

FastAPI est l'unique backend de l'interface Streamlit. Une photo est stockée sous une référence opaque et ses octets ne vont jamais dans l'état LangGraph. Le modèle reçoit la photo du technicien avant les figures sélectionnées. La réponse Pydantic n'accepte que les citations `(document_id, evidence_id, page)` réellement récupérées; les incidents MCP sont référencés séparément par leur ID.

## Frontière d'approbation

1. LangGraph persiste le brouillon exact dans SQLite, puis s'interrompt.
2. Streamlit affiche équipement, titre, description, références et tickets ouverts.
3. Seul `POST /reviews` reprend le thread. Un message de chat n'appelle jamais cette route.
4. Le backend lie la décision à l'acteur local géré côté serveur, au thread, au brouillon, à sa version et au hash canonique du contenu.
5. Après approbation seulement, un nœud dédié appelle `create_ticket` sur le vrai transport MCP stdio.
6. Le serveur MCP revérifie l'appelant, le jeton opaque, l'acteur indirectement lié, le hash et la version dans SQLite. La contrainte unique sur la clé dérivée du couple brouillon/version rend les doubles clics et les réponses perdues idempotents.

Les jetons ne sont ni placés dans l'état du graphe ni journalisés. L'audit conserve décision, acteur, date, résultat et ticket, mais aucune photo ni jeton. La démo écoute uniquement sur loopback; RBAC et déploiement restent hors périmètre (Tickets 5 à 7).
