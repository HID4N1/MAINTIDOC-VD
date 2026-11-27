# Modèles, agents et paramètres de génération

## Résumé

MaintiDoc n'utilise pas LangChain et ne contient aucun agent LLM autonome. Il utilise LangGraph pour un workflow déterministe d'approbation et appelle directement un VLM local via Ollama pour répondre aux questions documentaires.

Le système comprend un workflow LangGraph avec deux nœuds Python :

1. `prepare_draft` enregistre un brouillon et consulte les tickets ouverts.
2. `human_review` suspend le workflow jusqu'à une décision humaine explicite, puis rejette le brouillon ou crée le ticket.

Ces nœuds n'appellent pas de LLM et ne choisissent pas dynamiquement des outils. Le flux est `START → prepare_draft → human_review → END`.

## Modèles

| Modèle | Rôle | Exécution |
|---|---|---|
| `qwen3-vl:2b-instruct` | Génération multimodale texte/image | Locale via Ollama |
| `BAAI/bge-m3` | Embeddings texte et tables, 1 024 dimensions | CPU local |
| `sentence-transformers/clip-ViT-B-32` | Embeddings texte-image, 512 dimensions | CPU local |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | Reranking multilingue | CPU local |
| Whisper `small` | Transcription vocale | CPU local, int8 |
| Kokoro | Synthèse vocale française | Locale |

Ollama expose une API HTTP sur la boucle locale, par défaut `http://127.0.0.1:11434`. Ce n'est pas une API cloud. Les modèles Hugging Face peuvent nécessiter un téléchargement initial, mais leur inférence est locale. Aucun appel OpenAI, Anthropic, Gemini ou Groq n'est utilisé.

Qdrant fonctionne également en mode local embarqué dans `data/qdrant`. Les anciennes variables de cluster Qdrant éventuellement présentes dans un fichier `.env` ne sont pas utilisées par le chemin de production actuel.

## Paramètres de génération

| Variable | Défaut | But |
|---|---:|---|
| `MAINTIDOC_OLLAMA_NUM_CTX` | `8192` | Fenêtre de contexte totale |
| `MAINTIDOC_OLLAMA_NUM_PREDICT` | `1024` | Budget de sortie normal |
| `MAINTIDOC_OLLAMA_RETRY_NUM_PREDICT` | `2048` | Budget du seul retry après JSON tronqué ou invalide |
| `MAINTIDOC_OLLAMA_TIMEOUT_SECONDS` | `300` | Timeout d'un appel Ollama |
| `MAINTIDOC_OLLAMA_KEEP_ALIVE` | `5m` | Garde le VLM chargé entre deux questions rapprochées |
| `MAINTIDOC_OLLAMA_THINK` | `false` | Désactive le raisonnement caché du modèle Qwen configuré |
| `MAINTIDOC_LLM_TEMPERATURE` | `0` | Réduit la variabilité |
| `MAINTIDOC_LLM_SEED` | `42` | Stabilise les générations prises en charge par Ollama |
| `MAINTIDOC_EVIDENCE_MAX_CHARS` | `900` | Limite par preuve |
| `MAINTIDOC_EVIDENCE_TOTAL_CHARS` | `5400` | Limite globale des contenus de preuve |

Le backend récupère au maximum six preuves et transmet au maximum deux images. La sortie est contrainte par le schéma JSON `Answer`. Une réponse `answered` vide, sans citation ou contenant une citation hors de l'allowlist est remplacée par `needs_clarification`.

Le chemin interactif utilise `/turns/stream`. Ollama transmet ses fragments au backend, qui n'affiche progressivement que la valeur du champ JSON `answer`. Le dernier événement contient la réponse JSON complète après parsing et validation déterministe des citations. Un flux interrompu n'est pas ajouté à l'historique et l'interface conserve la question et la photo pour permettre un nouvel essai. Le chemin `/turns` non diffusé reste disponible pour les clients existants.

## Gestion des limites de tokens

Il n'existe pas de jeton d'authentification à renouveler ou à faire expirer dans le chemin Ollama local. Le risque concerne l'épuisement de la fenêtre de contexte ou du budget de sortie.

Avant l'appel, MaintiDoc réserve une partie de `num_ctx` au système, à la question, au schéma et à la sortie. Les preuves sont tronquées selon les deux budgets configurables. Si Ollama signale une fin pour cause de longueur ou renvoie un JSON invalide, le backend effectue exactement une nouvelle génération avec `MAINTIDOC_OLLAMA_RETRY_NUM_PREDICT`. Il n'existe aucune boucle de retry illimitée.

Pour un modèle plus petit ou une machine contrainte, réduire d'abord `MAINTIDOC_EVIDENCE_TOTAL_CHARS`. Augmenter `MAINTIDOC_OLLAMA_NUM_CTX` seulement si le modèle et la mémoire disponible le permettent. Si les réponses sont valides mais trop courtes, augmenter progressivement `MAINTIDOC_OLLAMA_NUM_PREDICT`, sans dépasser raisonnablement la fenêtre de contexte.

## Paramètres RAG et voix

- Chunks de 1 200 caractères avec 150 caractères de chevauchement, limités à une page PDF.
- Recherche dans les collections texte et image, fusion RRF par document/page, puis reranking de 24 candidats au maximum.
- Six preuves finales au maximum.
- Whisper : `beam_size=5`, filtre VAD actif et détection automatique de langue.
- Kokoro : langue française, voix `ff_siwis`, vitesse `1`, sortie WAV à 24 kHz.

## Fichiers de référence

- Configuration : `maintidoc/config.py` et `.env.example`
- Génération et validation : `maintidoc/generation.py`
- Orchestration HTTP : `maintidoc/api.py`
- Workflow humain : `maintidoc/graph.py`
- Recherche et reranking : `maintidoc/retrieval.py`
- Chunking : `maintidoc/ingestion.py`
- Voix : `app.py`
