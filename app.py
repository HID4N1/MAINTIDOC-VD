"""Interface Streamlit française de MaintiDoc (backend FastAPI requis)."""
from __future__ import annotations

import io
import uuid

import httpx
import streamlit as st

from maintidoc.config import settings

st.set_page_config(page_title="MaintiDoc", page_icon="🗂️", layout="wide")


def new_thread() -> None:
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.messages = []
    st.session_state.draft = None
    st.session_state.ticket_outcome = None
    st.session_state.question = ""
    st.session_state.photo_generation = st.session_state.get("photo_generation", 0) + 1


for key, value in {
    "thread_id": str(uuid.uuid4()), "messages": [], "draft": None,
    "ticket_outcome": None, "question": "", "photo_generation": 0,
    "equipment_context": "", "equipment_query": "", "equipment_result": None,
    "view": "Assistant",
}.items():
    st.session_state.setdefault(key, value)
if st.session_state.pop("clear_question_on_rerun", False):
    st.session_state.question = ""


@st.cache_resource(show_spinner="Chargement de Whisper…")
def whisper():
    from faster_whisper import WhisperModel
    return WhisperModel("small", device="cpu", compute_type="int8")


def transcribe(data: bytes) -> tuple[str, str]:
    segments, info = whisper().transcribe(io.BytesIO(data), beam_size=5, vad_filter=True)
    return " ".join(x.text.strip() for x in segments).strip(), info.language


@st.cache_resource(show_spinner="Chargement de la voix française…")
def tts_pipeline():
    from kokoro import KPipeline
    return KPipeline(lang_code="f")


def synthesize(text: str) -> bytes:
    import numpy as np
    import soundfile as sf
    chunks = []
    for _, _, audio in tts_pipeline()(text, voice="ff_siwis", speed=1):
        if hasattr(audio, "detach"):
            audio = audio.detach().cpu().numpy()
        chunks.append(np.asarray(audio, dtype=np.float32))
    if not chunks:
        raise ValueError("Aucun audio produit")
    output = io.BytesIO()
    sf.write(output, np.concatenate(chunks), 24000, format="WAV")
    return output.getvalue()


def api_error(response: httpx.Response) -> str:
    try:
        return str(response.json().get("detail") or "Réponse inattendue du service")
    except Exception:
        return "Réponse inattendue du service"


def post_turn(query: str, photo) -> bool:
    """Only explicit actions call this; successful turns are stored across reruns."""
    photo_ref = None
    photo_data = None
    if photo is not None:
        photo_data = {"name": photo.name, "type": photo.type, "bytes": photo.getvalue()}
    try:
        if photo_data:
            uploaded = httpx.post(
                f"{api}/photos", files={"photo": (photo_data["name"], photo_data["bytes"], photo_data["type"])}, timeout=30,
            )
            uploaded.raise_for_status()
            photo_ref = uploaded.json()["image_reference"]
        response = httpx.post(
            f"{api}/turns",
            json={"thread_id": st.session_state.thread_id, "query": query, "action": "question", "photo_path": photo_ref},
            timeout=240,
        )
        response.raise_for_status()
        st.session_state.messages.extend([
            {"role": "user", "text": query, "photo": photo_data},
            {"role": "assistant", **response.json()},
        ])
        st.session_state.clear_question_on_rerun = True
        st.session_state.photo_generation += 1
        return True
    except httpx.HTTPStatusError as exc:
        st.error(f"Demande impossible : {api_error(exc.response)}. Vous pouvez réessayer.")
    except httpx.RequestError:
        st.error("Service assistant indisponible. Votre question et votre photo sont conservées pour réessayer.")
    return False


def show_sources(message: dict) -> None:
    citations = message.get("citations") or []
    incidents = message.get("incident_ids") or []
    if citations or incidents:
        st.markdown("**Sources**")
    for citation in citations:
        document = citation.get("document_name") or citation.get("document_id") or "Manuel"
        label = f"{document} · page {citation.get('page', '—')}"
        identifier = citation.get("figure") or citation.get("evidence_id")
        if identifier:
            label += f" · {identifier}"
        st.caption(label)
    for incident in incidents:
        st.caption(f"Intervention {incident}")


def show_messages() -> None:
    for index, message in enumerate(st.session_state.messages):
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.write(message["text"])
                if message.get("photo"):
                    st.image(message["photo"]["bytes"], caption=message["photo"]["name"], width=180)
                continue
            answer = message.get("answer") or ""
            (st.warning if message.get("status") == "needs_clarification" else st.write)(answer)
            show_sources(message)
            for warning in message.get("uncertainties") or []:
                st.warning(warning)
            if voice_reply and answer and st.button("Écouter la réponse", key=f"speak-{index}"):
                try:
                    st.audio(synthesize(answer), format="audio/wav")
                except Exception:
                    st.error("Lecture vocale indisponible.")


def reconcile_review() -> dict | None:
    try:
        response = httpx.get(f"{api}/threads/{st.session_state.thread_id}/review", timeout=15)
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()
    except (httpx.RequestError, httpx.HTTPStatusError):
        return None


def decide_draft(decision: str) -> None:
    draft = st.session_state.draft
    try:
        response = httpx.post(
            f"{api}/reviews",
            json={"thread_id": st.session_state.thread_id, "draft_id": draft["draft_id"], "version": draft["version"], "decision": decision},
            timeout=60,
        )
        if response.status_code == 409:
            current = reconcile_review()
            if current and current.get("status") != "pending_review":
                st.session_state.ticket_outcome, st.session_state.draft = current, None
            else:
                st.error("Ce brouillon a changé. Relisez sa version actuelle avant de décider.")
            return
        response.raise_for_status()
        st.session_state.ticket_outcome, st.session_state.draft = response.json(), None
    except (httpx.RequestError, httpx.HTTPStatusError):
        current = reconcile_review()
        if current and current.get("status") != "pending_review":
            st.session_state.ticket_outcome, st.session_state.draft = current, None
        else:
            st.error("Résultat incertain. Réessayez pour réconcilier la même opération ; aucun nouveau ticket ne sera lancé.")


def show_ticket_review() -> None:
    outcome = st.session_state.ticket_outcome
    if outcome and outcome.get("status") == "created":
        st.success(f"Ticket créé · {(outcome.get('ticket') or {}).get('ticket_id', 'identifiant indisponible')}")
    elif outcome and outcome.get("status") == "rejected":
        st.info("Brouillon rejeté")
    draft = st.session_state.draft
    if not draft:
        return
    st.subheader("Ticket à valider")
    st.warning("Vérifiez le contenu exact : seule une action ci-dessous peut créer le ticket.")
    st.markdown(f"**Équipement**  \n{draft['equipment_id']}")
    st.markdown(f"**Titre**  \n{draft['title']}")
    st.markdown(f"**Description**  \n{draft['description']}")
    if draft.get("references"):
        st.markdown("**Références**")
        for reference in draft["references"]:
            st.caption(str(reference))
    if draft.get("open_tickets"):
        st.markdown("**Tickets ouverts liés**")
        for ticket in draft["open_tickets"]:
            st.write(f"{ticket.get('ticket_id', '—')} · {ticket.get('title', 'Sans titre')}")
    approve, reject = st.columns(2)
    if approve.button("Approuver et créer le ticket", type="primary", use_container_width=True):
        decide_draft("approve")
        st.rerun()
    if reject.button("Rejeter le brouillon", use_container_width=True):
        decide_draft("reject")
        st.rerun()


def prepare_ticket(equipment_id: str, title: str, description: str) -> None:
    try:
        response = httpx.post(
            f"{api}/turns",
            json={"thread_id": st.session_state.thread_id, "query": "", "action": "prepare_ticket", "equipment_id": equipment_id, "title": title, "description": description},
            timeout=60,
        )
        response.raise_for_status()
        st.session_state.draft, st.session_state.ticket_outcome = response.json()["review"], None
    except httpx.HTTPStatusError as exc:
        st.error(f"Brouillon impossible : {api_error(exc.response)}")
    except httpx.RequestError:
        st.error("Service de tickets indisponible. Aucun ticket n’a été créé.")


with st.sidebar:
    st.header("MaintiDoc")
    st.radio("Destination", ["Assistant", "Équipement"], key="view")
    if st.button("Nouvelle conversation", use_container_width=True):
        new_thread()
        st.rerun()
    with st.expander("Paramètres avancés"):
        api = st.text_input("API MaintiDoc", settings.api_url)
        st.caption(f"Modèle configuré par le backend : {settings.vlm_model}")
        voice_reply = st.checkbox("Activer la lecture vocale", value=False)
        if st.button("Tester le service"):
            try:
                response = httpx.get(f"{api}/health", timeout=3)
                response.raise_for_status()
                st.success("Service disponible")
            except Exception:
                st.error("Service indisponible. Vérifiez que FastAPI est démarré.")

st.title("MaintiDoc")

if st.session_state.view == "Assistant":
    st.caption("Posez une question de maintenance, joignez une photo si nécessaire, puis consultez les sources.")
    show_messages()
    if not st.session_state.messages:
        st.write("Exemples — un clic envoie immédiatement la question :")
        examples = [
            "Que signifie le voyant orange sur la baie SAN-LAB 2000 ?",
            "Le disque B03 du SAN-LAB-2000 a-t-il déjà eu une pré-alerte ?",
        ]
        for index, example in enumerate(examples):
            if st.button(example, key=f"example-{index}", use_container_width=True):
                with st.spinner("Traitement de votre demande…"):
                    if post_turn(example, None):
                        st.rerun()
    if st.session_state.equipment_context:
        st.info(f"Contexte équipement : {st.session_state.equipment_context}")
    photo = st.file_uploader("Joindre une photo (facultatif)", type=["jpg", "jpeg", "png", "webp"], key=f"photo-{st.session_state.photo_generation}")
    if photo is not None:
        preview, remove = st.columns([3, 1])
        preview.image(photo.getvalue(), caption=photo.name, width=180)
        if remove.button("Retirer la photo", use_container_width=True):
            st.session_state.photo_generation += 1
            st.rerun()
    audio = st.audio_input("Dicter la question (facultatif)")
    if st.button("Transcrire l’enregistrement", disabled=audio is None):
        try:
            text, language = transcribe(audio.getvalue())
            if text:
                st.session_state.question = text
                st.info(f"Langue détectée : {language}. Le texte reste modifiable.")
                st.rerun()
        except Exception:
            st.error("Transcription indisponible. Vous pouvez saisir la question au clavier.")
    with st.form("question-form", clear_on_submit=False):
        st.text_area("Votre question", key="question", placeholder="Décrivez le problème ou posez une question sur le manuel…")
        submitted = st.form_submit_button("Envoyer la question", type="primary", use_container_width=True)
    if submitted:
        query = st.session_state.question.strip()
        if not query:
            st.warning("Saisissez une question avant l’envoi.")
        else:
            with st.spinner("Traitement de votre demande…"):
                if post_turn(query, photo):
                    st.rerun()
    show_ticket_review()
    with st.expander("Préparer un ticket dans cette conversation"):
        with st.form("draft-form"):
            ticket_equipment = st.text_input("Identifiant équipement", value=st.session_state.equipment_context, placeholder="SAN-LAB-2000")
            ticket_title = st.text_input("Titre du ticket")
            ticket_description = st.text_area("Description exacte")
            draft_submitted = st.form_submit_button("Préparer le brouillon")
        if draft_submitted:
            if not all(x.strip() for x in (ticket_equipment, ticket_title, ticket_description)):
                st.warning("Renseignez l’équipement, le titre et la description.")
            else:
                prepare_ticket(ticket_equipment.strip(), ticket_title.strip(), ticket_description.strip())
                if st.session_state.draft:
                    st.rerun()
else:
    st.header("Équipement")
    st.caption("Consultez séparément les tickets ouverts et l’historique des interventions.")
    with st.form("equipment-form"):
        equipment = st.text_input("Identifiant équipement", key="equipment_query", placeholder="SAN-LAB-2000")
        searched = st.form_submit_button("Rechercher", type="primary")
    if searched:
        equipment = equipment.strip()
        st.session_state.equipment_result = {"equipment_id": equipment, "history": None, "tickets": None, "errors": {}}
        if not equipment:
            st.session_state.equipment_result["errors"]["general"] = "Saisissez un identifiant équipement."
        else:
            for name, path in (("history", "history"), ("tickets", "open-tickets")):
                try:
                    response = httpx.get(f"{api}/equipment/{equipment}/{path}", timeout=30)
                    if response.status_code == 404:
                        st.session_state.equipment_result["errors"][name] = "Équipement inconnu. Vérifiez l’identifiant."
                    else:
                        response.raise_for_status()
                        st.session_state.equipment_result[name] = response.json()[name]
                except httpx.RequestError:
                    st.session_state.equipment_result["errors"][name] = "Service de maintenance indisponible. Réessayez plus tard."
                except httpx.HTTPStatusError:
                    st.session_state.equipment_result["errors"][name] = "Lecture impossible. Réessayez plus tard."
    result = st.session_state.equipment_result
    if result:
        for error in dict.fromkeys(result["errors"].values()):
            st.error(error)
        if result["tickets"] is not None:
            st.subheader("Tickets ouverts")
            if not result["tickets"]:
                st.info("Aucun ticket ouvert pour cet équipement.")
            for ticket in result["tickets"]:
                status = ticket.get("status")
                text = f"{ticket.get('ticket_id', '—')} · {ticket.get('title', 'Sans titre')}"
                st.write(text + (f" · {status}" if status else ""))
        if result["history"] is not None:
            st.subheader("Historique des interventions")
            if not result["history"]:
                st.info("Aucune intervention enregistrée pour cet équipement.")
            for incident in sorted(result["history"], key=lambda item: item.get("occurred_at") or "", reverse=True):
                st.write(f"{incident.get('incident_id', '—')} · {incident.get('occurred_at', 'Date inconnue')}")
                st.caption(incident.get("summary") or "Description indisponible")
        if result["history"] is not None or result["tickets"] is not None:
            if st.button("Poser une question sur cet équipement"):
                st.session_state.equipment_context = result["equipment_id"]
                st.session_state.question = f"Concernant {result['equipment_id']} : "
                st.session_state.view = "Assistant"
                st.rerun()

st.divider()
st.caption("Une phrase de conversation ne constitue jamais une approbation de ticket.")
