"""Interface Streamlit française de MaintiDoc (backend FastAPI requis)."""
from __future__ import annotations
import io, uuid
import httpx
import streamlit as st
from maintidoc.config import settings

st.set_page_config(page_title="MaintiDoc | SAN",page_icon="🗂️",layout="wide")
st.title("MaintiDoc · Assistant SAN")
st.caption("RAG multimodal local, données de maintenance MCP et approbation humaine explicite.")
st.session_state.setdefault("thread_id",str(uuid.uuid4())); st.session_state.setdefault("question","Que signifie le voyant orange sur le SAN-LAB-2000 ?")

@st.cache_resource(show_spinner="Chargement de Whisper…")
def whisper():
    from faster_whisper import WhisperModel
    return WhisperModel("small",device="cpu",compute_type="int8")

def transcribe(data):
    segments,info=whisper().transcribe(io.BytesIO(data),beam_size=5,vad_filter=True)
    return " ".join(x.text.strip() for x in segments).strip(),info.language

@st.cache_resource(show_spinner="Chargement de la voix française…")
def tts_pipeline():
    from kokoro import KPipeline
    return KPipeline(lang_code="f")

def synthesize(text):
    import numpy as np
    import soundfile as sf
    chunks=[]
    for _,_,audio in tts_pipeline()(text,voice="ff_siwis",speed=1):
        if hasattr(audio,"detach"): audio=audio.detach().cpu().numpy()
        chunks.append(np.asarray(audio,dtype=np.float32))
    if not chunks: raise ValueError("Aucun audio produit")
    output=io.BytesIO(); sf.write(output,np.concatenate(chunks),24000,format="WAV"); return output.getvalue()

api=st.sidebar.text_input("API MaintiDoc",settings.api_url)
voice_reply=st.sidebar.checkbox("Lire les réponses à voix haute",value=False)
if st.sidebar.button("Tester le backend"):
    try: st.sidebar.success(httpx.get(f"{api}/health",timeout=3).json())
    except Exception as exc: st.sidebar.error(f"Backend indisponible: {exc}")

tab_doc,tab_ops,tab_ticket=st.tabs(["Question documentaire","Contexte équipement","Créer un ticket"])
with tab_doc:
    photo=st.file_uploader("Photo du technicien (facultative)",type=["jpg","jpeg","png","webp"])
    audio=st.audio_input("Question vocale (facultative)")
    if st.button("Transcrire",disabled=audio is None):
        try:
            text,language=transcribe(audio.getvalue())
            if text: st.session_state.question=text; st.info(f"Langue détectée: {language}. Le texte reste modifiable.")
        except Exception as exc: st.error(f"Transcription indisponible: {exc}")
    question=st.text_area("Question",key="question")
    if st.button("Interroger le manuel",type="primary"):
        try:
            photo_ref=None
            if photo:
                uploaded=httpx.post(f"{api}/photos",files={"photo":(photo.name,photo.getvalue(),photo.type)},timeout=30); uploaded.raise_for_status(); photo_ref=uploaded.json()["image_reference"]
            response=httpx.post(f"{api}/turns",json={"thread_id":st.session_state.thread_id,"query":question,"action":"question","photo_path":photo_ref},timeout=240); response.raise_for_status(); result=response.json()
            answer=result.get("answer") or ""; st.write(answer)
            for citation in result.get("citations",[]): st.caption(f"{citation['evidence_id']} · page {citation['page']}")
            for warning in result.get("uncertainties",[]): st.warning(warning)
            if voice_reply and answer:
                try: st.audio(synthesize(answer),format="audio/wav")
                except Exception as exc: st.error(f"Synthèse vocale indisponible: {exc}")
        except Exception as exc: st.error(f"Question impossible: {exc}")
with tab_ops:
    equipment=st.text_input("Identifiant équipement",value="SAN-LAB-2000",key="ops_equipment")
    if st.button("Lire l'historique et les tickets ouverts"):
        try:
            response=httpx.get(f"{api}/equipment/{equipment}",timeout=30); response.raise_for_status(); result=response.json()
            st.subheader("Historique"); st.dataframe(result["history"],hide_index=True)
            st.subheader("Tickets ouverts"); st.dataframe(result["open_tickets"],hide_index=True)
        except Exception as exc: st.error(f"Contexte opérationnel indisponible: {exc}")
with tab_ticket:
    equipment=st.text_input("Équipement exact",value="SAN-LAB-2000",key="ticket_equipment")
    title=st.text_input("Titre",value="Diagnostic du voyant orange")
    description=st.text_area("Description exacte",value="Contrôler la cause documentée du voyant orange et consigner le diagnostic.")
    if st.button("Préparer le brouillon"):
        try:
            response=httpx.post(f"{api}/turns",json={"thread_id":st.session_state.thread_id,"query":"","action":"prepare_ticket","equipment_id":equipment,"title":title,"description":description},timeout=60); response.raise_for_status(); st.session_state.review=response.json()["review"]
        except Exception as exc: st.error(f"Brouillon impossible: {exc}")
    review=st.session_state.get("review")
    if review:
        st.warning("Vérifiez le contenu exact avant toute création.")
        st.json({k:review[k] for k in ("equipment_id","title","description","references","open_tickets")})
        approve,reject=st.columns(2)
        decision="approve" if approve.button("Approuver et créer",type="primary") else "reject" if reject.button("Rejeter") else None
        if decision:
            try:
                response=httpx.post(f"{api}/reviews",json={"thread_id":st.session_state.thread_id,"draft_id":review["draft_id"],"version":review["version"],"decision":decision},timeout=60); response.raise_for_status(); result=response.json()
                st.success(f"Résultat: {result['status']}"+(f" · {result['ticket']['ticket_id']}" if result.get("ticket") else "")); del st.session_state.review
            except Exception as exc: st.error(f"Décision impossible: {exc}")
st.divider(); st.caption("Démo locale loopback. Une phrase de chat ne constitue jamais une approbation.")
