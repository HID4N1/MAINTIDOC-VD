# MaintiDoc — Guide de démarrage local

Ce guide démarre MaintiDoc jusqu'au périmètre Ticket 4 sur macOS Apple Silicon. Les commandes supposent que le projet se trouve dans:

```text
/Users/hidan/Desktop/multimodal-rag
```

## 1. Ouvrir le projet

```bash
cd /Users/hidan/Desktop/multimodal-rag
```

MaintiDoc utilise `.venv`, et non `venv`:

```bash
.venv/bin/python --version
```

La version validée pendant la recette était Python 3.13.3.

## 2. Créer l'environnement si `.venv` n'existe pas

Ne faire cette étape que pour une installation propre:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements-dev.txt
```

Vérifier les dépendances:

```bash
.venv/bin/python -m pip check
```

### Voix facultative

Kokoro impose une version de NumPy incompatible avec le stockage Qdrant local sous Python 3.13. Pour activer Whisper et Kokoro, utiliser Python 3.11 ou 3.12 dans un environnement séparé, puis installer:

```bash
.venv/bin/python -m pip install -r requirements-voice.txt
```

La question saisie au clavier et les réponses textuelles fonctionnent sans ces dépendances vocales.

## 3. Configurer l'application

Pour une installation propre:

```bash
cp .env.example .env
```

Valeurs locales recommandées dans `.env`:

```dotenv
MAINTIDOC_DATA_DIR=./data
MAINTIDOC_MANUAL=./source/Manuel_Maintenance_SAN_Projet_Integrateur.pdf
MAINTIDOC_API_URL=http://127.0.0.1:8000
OLLAMA_URL=http://127.0.0.1:11434
MAINTIDOC_VLM_MODEL=qwen3-vl:2b-instruct
MAINTIDOC_TEXT_MODEL=BAAI/bge-m3
MAINTIDOC_CLIP_MODEL=sentence-transformers/clip-ViT-B-32
MAINTIDOC_RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1
MAINTIDOC_OLLAMA_NUM_CTX=8192
MAINTIDOC_OLLAMA_NUM_PREDICT=1024
DISABLE_SAFETENSORS_CONVERSION=true
```

Ne jamais committer `.env`, les jetons, les clés API ou les données locales.

## 4. Installer et vérifier Ollama

Lancer l'application Ollama, ou démarrer le service depuis un terminal:

```bash
ollama serve
```

Dans un autre terminal, installer le modèle validé:

```bash
ollama pull qwen3-vl:2b-instruct
```

Ne pas télécharger `qwen3.5:4b` pour cette configuration.

Vérifier le service et le tag exact:

```bash
curl http://127.0.0.1:11434/api/tags
```

La réponse doit contenir `qwen3-vl:2b-instruct` et la capacité `vision`.

Vérification depuis l'interpréteur qui exécutera FastAPI:

```bash
.venv/bin/python - <<'PY'
import json
import urllib.request

with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=5) as response:
    models = json.load(response)["models"]

for model in models:
    print(model["name"], model.get("capabilities", []))
PY
```

## 5. Indexer le manuel SAN

Important: FastAPI doit être arrêté avant l'indexation. Qdrant est utilisé en mode local embarqué et un seul processus peut ouvrir `data/qdrant` à la fois.

Vérifier la présence du manuel:

```bash
ls -lh source/Manuel_Maintenance_SAN_Projet_Integrateur.pdf
```

Lancer l'indexation de production:

```bash
.venv/bin/python -m scripts.index_manual
```

La première exécution télécharge les modèles suivants et peut prendre plusieurs minutes:

- `BAAI/bge-m3` pour le texte et les tableaux;
- `sentence-transformers/clip-ViT-B-32` pour les images;
- `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` pour le reranking multilingue.

Résultat attendu avec le manuel fourni:

```text
26 preuves indexées pour Manuel_Maintenance_SAN_Projet_Integrateur.pdf
```

Les collections persistantes validées contiennent:

- `maintidoc_text_v3`: 20 points, dimension 1024;
- `maintidoc_image_v3`: 6 points, dimension 512.

Relancer la même commande vérifie l'idempotence. Les comptes doivent rester à 20 et 6:

```bash
.venv/bin/python -m scripts.index_manual
```

### Index de test léger

Pour tester l'ingestion sans télécharger les modèles de production:

```bash
.venv/bin/python -m scripts.index_manual --lightweight
```

Cet index est enregistré dans `data/qdrant-lightweight` et n'est pas utilisé par FastAPI.

## 6. Démarrer FastAPI

Dans le premier terminal:

```bash
cd /Users/hidan/Desktop/multimodal-rag
.venv/bin/uvicorn maintidoc.api:app \
  --host 127.0.0.1 \
  --port 8000
```

Laisser ce terminal ouvert. Vérifier le backend depuis un autre terminal:

```bash
curl http://127.0.0.1:8000/health
```

Résultat attendu:

```json
{"status":"ok"}
```

Documentation interactive:

```text
http://127.0.0.1:8000/docs
```

## 7. Démarrer Streamlit

Dans un deuxième terminal:

```bash
cd /Users/hidan/Desktop/multimodal-rag
.venv/bin/streamlit run app.py \
  --server.address 127.0.0.1 \
  --server.port 8501
```

Ouvrir:

```text
http://127.0.0.1:8501
```

Vérification rapide:

```bash
curl -I http://127.0.0.1:8501
```

## 8. Démonstration documentaire et photo

Dans l'onglet **Question documentaire**:

1. Poser la question:

   ```text
   Que signifie le voyant orange sur le SAN-LAB 2000 ?
   ```

2. Le résultat attendu demande une clarification, car le manuel associe la couleur orange à plusieurs codes.
3. Contrôler la citation `P005-TEXT-000`, page physique 5.
4. Ajouter une photo du technicien avec le sélecteur de fichier.
5. Pour vérifier la lecture de la couverture, poser:

   ```text
   Que voyez-vous sur la photo du technicien ? Transcrivez le titre ou les identifiants visibles, sans les inventer.
   ```

Avec le recadrage de couverture utilisé en recette, le modèle a transcrit:

```text
MANUEL DE MAINTENANCE D'UN SYSTEME SAN PROJET INTEGRATEUR
```

## 9. Vérifier MCP et le contexte équipement

Dans l'onglet **Contexte équipement**:

1. Saisir `SAN-LAB-2000`.
2. Cliquer sur **Lire l'historique et les tickets ouverts**.
3. Vérifier les incidents `INC-104`, `INC-117`, `INC-125` et `INC-130`.
4. Vérifier notamment:

   ```text
   INC-117 — Disque B03 — Pré-alerte; examen du groupe de protection.
   ```

5. Le ticket ouvert `DEMO-OPEN-001` doit être clairement marqué `[FICTION]`.

La même vérification par API:

```bash
curl http://127.0.0.1:8000/equipment/SAN-LAB-2000
```

Les lectures et la création passent par le serveur MCP stdio officiel. Les trois outils exposés sont:

- `get_equipment_history`;
- `get_open_tickets`;
- `create_ticket`.

## 10. Vérifier l'approbation humaine

Dans l'onglet **Créer un ticket**:

1. Saisir exactement l'équipement, le titre et la description.
2. Cliquer sur **Préparer le brouillon**.
3. Relire le contenu exact et les tickets ouverts liés.
4. Vérifier qu'aucun ticket n'a encore été créé.
5. Cliquer explicitement sur **Approuver et créer**, ou sur **Rejeter**.

Une phrase de chat comme `oui, crée-le` ne constitue jamais une approbation.

Comportement attendu:

```text
Préparation du brouillon: +0 ticket
Approbation explicite:    +1 ticket
Nouvelle soumission:      +0 ticket
```

La deuxième soumission de la décision est rejetée comme périmée. Le serveur MCP conserve également une clé d'opération unique pour rendre la création idempotente.

## 11. Exécuter les tests

Les tests utilisent des données temporaires et des doubles déterministes pour les cas qui ne doivent pas appeler Ollama:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q maintidoc app.py scripts tests
.venv/bin/python -m pip check
git diff --check
```

Résultat de référence:

```text
8 passed
No broken requirements found.
```

Le warning Starlette/AnyIO actuellement affiché par un test est une dépréciation amont et ne fait pas échouer la suite.

## 12. Arrêter les services

Dans chaque terminal FastAPI, Streamlit ou `ollama serve`, appuyer sur:

```text
Ctrl+C
```

Si Ollama est lancé comme application macOS, il peut rester actif après l'arrêt des deux processus Python.

## 13. Réindexer ou repartir proprement

Pour réindexer le manuel:

1. arrêter FastAPI;
2. lancer `.venv/bin/python -m scripts.index_manual`;
3. redémarrer FastAPI;
4. garder Streamlit ouvert ou le redémarrer.

Les données sont stockées sous `data/` et exclues de Git. Pour une remise à zéro récupérable, arrêter tous les services puis déplacer le dossier au lieu de le supprimer:

```bash
mv data "data-backup-$(date +%Y%m%d-%H%M%S)"
mkdir data
```

Réindexer ensuite le manuel.

## 14. Dépannage

### Ollama inaccessible

```bash
curl http://127.0.0.1:11434/api/tags
```

Si la connexion échoue, lancer Ollama et vérifier que `.env` contient:

```dotenv
OLLAMA_URL=http://127.0.0.1:11434
```

### Modèle absent

```bash
ollama pull qwen3-vl:2b-instruct
```

### Erreur de contexte Ollama

Conserver au minimum:

```dotenv
MAINTIDOC_OLLAMA_NUM_CTX=8192
MAINTIDOC_OLLAMA_NUM_PREDICT=1024
```

### Qdrant indique que le dossier est déjà utilisé

Arrêter FastAPI avant l'indexation. Le backend détient le verrou de `data/qdrant` pendant son exécution.

### Manque d'espace disque pendant le téléchargement

Le couple BGE-M3 et CLIP occupe plusieurs gigaoctets. Le reranker compact configuré pour cette machine est:

```dotenv
MAINTIDOC_RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1
```

Éviter `BAAI/bge-reranker-v2-m3` sur cette machine si l'espace libre est limité.

### Port déjà utilisé

Identifier le processus:

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
lsof -nP -iTCP:8501 -sTCP:LISTEN
```

Arrêter l'ancien processus avant de redémarrer MaintiDoc.
