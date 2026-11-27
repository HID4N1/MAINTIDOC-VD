from __future__ import annotations

import hashlib
import math
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, FilterSelector, MatchValue, PointStruct, VectorParams

TEXT_COLLECTION="maintidoc_text_v3"; IMAGE_COLLECTION="maintidoc_image_v3"


class HashEmbedder:
    """Embeddings déterministes hors ligne; remplacer par BGE-M3/CLIP en démo réelle."""
    size=64
    def encode(self, values: list[str]) -> list[list[float]]:
        output=[]
        for value in values:
            vector=[0.0]*self.size
            for token in value.lower().split():
                raw=hashlib.sha256(token.encode()).digest(); idx=int.from_bytes(raw[:2],"big")%self.size; vector[idx]+=1 if raw[2]%2 else -1
            norm=math.sqrt(sum(x*x for x in vector)) or 1; output.append([x/norm for x in vector])
        return output


class BGETextEmbedder:
    size=1024
    def __init__(self,model_name="BAAI/bge-m3"):
        from sentence_transformers import SentenceTransformer
        self.model=SentenceTransformer(model_name,device="cpu")
    def encode(self,values): return self.model.encode(values,normalize_embeddings=True,show_progress_bar=False).tolist()


class CLIPEmbedder:
    size=512
    def __init__(self,model_name="sentence-transformers/clip-ViT-B-32"):
        from sentence_transformers import SentenceTransformer
        self.model=SentenceTransformer(model_name,device="cpu")
    def encode(self,values): return self.model.encode(values,normalize_embeddings=True,show_progress_bar=False).tolist()
    def encode_images(self,paths):
        from PIL import Image
        images=[Image.open(path).convert("RGB") for path in paths]
        return self.model.encode(images,normalize_embeddings=True,show_progress_bar=False).tolist()


class MultilingualReranker:
    def __init__(self,model_name="cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",max_candidates=24):
        from sentence_transformers import CrossEncoder
        self.model=CrossEncoder(model_name,device="cpu"); self.max_candidates=max_candidates
    def rerank(self,query,hits):
        bounded=hits[:self.max_candidates]
        scores=self.model.predict([(query,h["content"]) for h in bounded])
        return [h for _,h in sorted(zip(scores,bounded),key=lambda x:-x[0])]


class PersistentIndex:
    def __init__(self,path: Path,text_embedder=None,image_embedder=None,reranker=None):
        path.mkdir(parents=True,exist_ok=True); self.client=QdrantClient(path=str(path)); self.text_embedder=text_embedder or HashEmbedder(); self.image_embedder=image_embedder or HashEmbedder(); self.reranker=reranker

    def _ensure(self,name,size):
        if not self.client.collection_exists(name): self.client.create_collection(name,vectors_config=VectorParams(size=size,distance=Distance.COSINE))

    def ingest(self,document: dict,records: list[dict]) -> int:
        for collection,kind in ((TEXT_COLLECTION,"text"),(IMAGE_COLLECTION,"image")):
            embedder=self.image_embedder if kind=="image" else self.text_embedder
            self._ensure(collection,embedder.size)
            filt=Filter(must=[FieldCondition(key="document_id",match=MatchValue(value=document["document_id"]))])
            self.client.delete(collection,FilterSelector(filter=filt),wait=True)
            selected=[r for r in records if (r["evidence_type"]=="image") == (kind=="image")]
            if not selected: continue
            if kind=="image" and hasattr(embedder,"encode_images"):
                vectors=embedder.encode_images([r["image_path"] for r in selected])
            else: vectors=embedder.encode([r["content"] for r in selected])
            points=[PointStruct(id=str(uuid5(NAMESPACE_URL,f'{r["document_hash"]}:{r["evidence_id"]}')),vector=v,payload=r) for r,v in zip(selected,vectors)]
            self.client.upsert(collection,points,wait=True)
        return len(records)

    def search(self,query: str,limit: int=8) -> list[dict]:
        ranked=[]
        for collection,embedder in ((TEXT_COLLECTION,self.text_embedder),(IMAGE_COLLECTION,self.image_embedder)):
            if not self.client.collection_exists(collection): continue
            vector=embedder.encode([query])[0]
            points=self.client.query_points(collection,query=vector,limit=limit,with_payload=True).points
            for rank,point in enumerate(points,1): ranked.append({**point.payload,"rank":rank,"score":float(point.score),"source":collection})
        fused=rerank_rrf(query,ranked,max(limit,24) if self.reranker else limit)
        return (self.reranker.rerank(query,fused) if self.reranker else fused)[:limit]

    def close(self): self.client.close()


def rerank_rrf(query: str,hits: list[dict],limit: int=8) -> list[dict]:
    # Page RRF inclut l'identité du document; bonus lexical multilingue borné.
    query_terms=set(query.lower().split()); pages={}
    for hit in hits:
        key=(hit["document_id"],hit["page"]); pages.setdefault(key,{"rrf":0.0,"hits":[]}); pages[key]["rrf"]+=1/(60+hit["rank"]); pages[key]["hits"].append(hit)
    ordered=sorted(pages.values(),key=lambda x:-x["rrf"])
    result=[]
    for page in ordered:
        ranked=sorted(page["hits"],key=lambda h:(-min(.2,len(query_terms & set(h["content"].lower().split()))*.02),-h["score"]))
        result.extend(ranked)
    return result[:limit]


def validate_citations(answer, evidence: list[dict]) -> bool:
    allowed={(e["document_id"],e["evidence_id"],e["page"]) for e in evidence}
    return all((c.document_id,c.evidence_id,c.page) in allowed for c in answer.citations)


def production_index(path: Path):
    from .config import settings
    return PersistentIndex(path,BGETextEmbedder(settings.text_model),CLIPEmbedder(settings.clip_model),MultilingualReranker(settings.reranker_model))
