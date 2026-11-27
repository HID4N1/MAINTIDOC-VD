from __future__ import annotations

import hashlib
import io
import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pymupdf
from PIL import Image


def digest(data: bytes) -> str: return hashlib.sha256(data).hexdigest()


def document_id(name: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"maintidoc-document:{Path(name).name}"))


def extract_pdf(path: Path, image_dir: Path, require_ocr: bool = False) -> tuple[dict, list[dict]]:
    data=path.read_bytes(); doc_hash=digest(data); doc_id=document_id(path.name)
    target=image_dir/doc_id/doc_hash; target.mkdir(parents=True,exist_ok=True)
    records=[]
    with pymupdf.open(stream=data,filetype="pdf") as pdf:
        for index,page in enumerate(pdf):
            number=index+1; text=page.get_text("text",sort=True).strip()
            if not text and require_ocr:
                try:
                    text=page.get_textpage_ocr().extractText().strip()
                except Exception as exc:
                    raise RuntimeError("OCR requis mais Tesseract/PyMuPDF OCR est indisponible. Installez tesseract et ses données de langue.") from exc
            if text:
                for chunk_index,chunk in enumerate(split(text)):
                    eid=f"P{number:03d}-TEXT-{chunk_index:03d}"
                    records.append({"document_id":doc_id,"document_name":path.name,"document_hash":doc_hash,"evidence_id":eid,"evidence_type":"text","page":number,"content":chunk,"figure":None,"image_path":None})
            try:
                for table_index,table in enumerate(page.find_tables().tables,1):
                    rows=[[str(v or "").strip() for v in row] for row in table.extract()]
                    content="\n".join(" | ".join(row) for row in rows if any(row))
                    if content:
                        records.append({"document_id":doc_id,"document_name":path.name,"document_hash":doc_hash,"evidence_id":f"P{number:03d}-TABLE-{table_index:03d}","evidence_type":"table","page":number,"content":content,"figure":f"table-{table_index}","image_path":None})
            except Exception: pass
            seen=set()
            for image_index,info in enumerate(page.get_images(full=True),1):
                xref=info[0]
                if xref in seen: continue
                seen.add(xref)
                try:
                    raw=pdf.extract_image(xref)["image"]; im=Image.open(io.BytesIO(raw)).convert("RGB")
                    if im.width < 120 or im.height < 85: continue
                    eid=f"P{number:03d}-IMAGE-{image_index:03d}"; image_path=target/f"{eid}.png"; im.save(image_path)
                    records.append({"document_id":doc_id,"document_name":path.name,"document_hash":doc_hash,"evidence_id":eid,"evidence_type":"image","page":number,"content":f"Figure {image_index}, {im.width}x{im.height}","figure":f"figure-{image_index}","image_path":str(image_path)})
                except Exception: continue
    return {"document_id":doc_id,"document_name":path.name,"document_hash":doc_hash},records


def split(text: str, size: int=1200, overlap: int=150) -> list[str]:
    normalized=re.sub(r"\s+"," ",text).strip(); result=[]; start=0
    while start < len(normalized):
        end=min(len(normalized),start+size)
        if end < len(normalized):
            boundary=normalized.rfind(" ",start,end)
            if boundary > start+size//2: end=boundary
        result.append(normalized[start:end]);
        if end == len(normalized): break
        start=end-overlap
    return result
