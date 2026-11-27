from maintidoc.config import settings
from maintidoc.ingestion import extract_pdf
import argparse
from maintidoc.retrieval import PersistentIndex, production_index

parser=argparse.ArgumentParser(); parser.add_argument("--lightweight",action="store_true",help="Embeddings de hachage déterministes, uniquement pour tests hors ligne")
args=parser.parse_args()
document,records=extract_pdf(settings.manual_path,settings.data_dir/"images")
index=PersistentIndex(settings.data_dir/"qdrant-lightweight") if args.lightweight else production_index(settings.qdrant_path)
print(f"{index.ingest(document,records)} preuves indexées pour {document['document_name']} ({document['document_hash'][:12]}).")
index.close()
