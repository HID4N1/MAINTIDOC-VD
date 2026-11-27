"""Interface Streamlit française de MaintiDoc (backend FastAPI requis)."""
from __future__ import annotations

import io
import json
import uuid
from pathlib import Path

import httpx
import streamlit as st

from maintidoc.config import settings

ASSETS = Path(__file__).parent / "assets"
MARK = ASSETS / "maintidoc-mark.svg"
MARK_LIGHT = ASSETS / "maintidoc-mark-light.svg"

st.set_page_config(page_title="MaintiDoc", page_icon=str(MARK), layout="wide")


def apply_brand_theme() -> None:
    """One centralized, stable-hook stylesheet for the product shell and surfaces."""
    st.markdown(
        """
        <style>
        :root {
          --md-petrol: #10343B; --md-ivory: #F6F7F3; --md-white: #FFFFFF;
          --md-ink: #182C30; --md-slate: #52666A; --md-teal: #006D70;
          --md-mint: #DDF3ED; --md-border: #D6E0DC; --md-amber: #805000;
          --md-amber-bg: #FFF2D4; --md-green: #176044; --md-green-bg: #E4F3EA;
          --md-red: #A13333; --md-red-bg: #FCECEC;
        }
        body { font-family: Inter, ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
        [data-testid="stAppViewContainer"] { background: var(--md-ivory); color: var(--md-ink); }
        [data-testid="stMainBlockContainer"] { max-width: 1040px; padding: 2rem 3.5rem 5rem; }
        [data-testid="stSidebar"] { background: var(--md-petrol); border-right: 0; min-width: 232px; }
        [data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding: 1.25rem 1rem 1.5rem; }
        [data-testid="stSidebar"] * { color: #F6F7F3; }
        [data-testid="stSidebar"] input, [data-testid="stSidebar"] textarea { color: var(--md-ink); }
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p { color: #BFD0CD; }
        [data-testid="stSidebar"] [data-testid="stExpander"] { border-color: #34565C; background: #163E45; border-radius: 12px; }
        [data-testid="stSidebar"] [data-testid="stRadio"] > div { gap: .3rem; width: 100%; }
        [data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] {
          width: 100%; min-height: 44px; justify-content: flex-start; padding: .55rem .75rem;
          border-radius: 10px; border: 1px solid transparent; cursor: pointer;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child { display: none; }
        [data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) {
          background: #1B4A51; border-color: #2D5B61; box-shadow: inset 3px 0 0 #8DDECC;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) p { color: #FFFFFF; font-weight: 650; }
        [data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:focus-within { outline: 3px solid #8DDECC; outline-offset: 2px; }
        [data-testid="stHeader"] { background: color-mix(in srgb, var(--md-ivory) 88%, transparent); }
        h1, h2, h3 { color: var(--md-ink); letter-spacing: -.02em; }
        html body [data-testid="stMainBlockContainer"] h1 { font-size: 32px; line-height: 1.15; }
        h2 { font-size: 1.35rem; line-height: 1.25; }
        p, li, label { font-size: .98rem; }
        [data-testid="stCaptionContainer"] p { color: var(--md-slate); font-size: .82rem; line-height: 1.45; }
        [data-testid="stBaseButton-primary"] {
          background: var(--md-teal); border-color: var(--md-teal); min-height: 42px; font-weight: 650;
          box-shadow: 0 1px 2px rgb(16 52 59 / 12%);
        }
        [data-testid="stBaseButton-primary"]:hover { background: #005B5E; border-color: #005B5E; }
        [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
          color: #F6F7F3; background: transparent; border-color: #6E8B90; min-height: 42px;
        }
        [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover { background: #1B4A51; border-color: #8DDECC; }
        [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:focus-visible { outline: 3px solid #8DDECC !important; outline-offset: 2px; }
        [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:disabled { color: #9BB0AD; border-color: #45646A; background: transparent; opacity: .72; }
        [data-testid="stBaseButton-primary"]:focus-visible,
        input:focus-visible, textarea:focus-visible, button:focus-visible {
          outline: 3px solid rgb(0 109 112 / 24%) !important; outline-offset: 2px;
        }
        [data-testid="stTextInputRootElement"], [data-testid="stTextArea"] textarea,
        [data-testid="stFileUploaderDropzone"] { border-color: var(--md-border); border-radius: 10px; background: var(--md-white); }
        [data-testid="stTextArea"] textarea::placeholder, [data-testid="stTextInput"] input::placeholder { color: #64777B; opacity: 1; }
        [data-testid="stTextInputRootElement"]:focus-within, [data-testid="stTextArea"]:focus-within,
        [data-testid="stFileUploaderDropzone"]:focus-within { border-color: var(--md-teal); box-shadow: 0 0 0 3px rgb(0 109 112 / 12%); }
        main div[data-testid="stVerticalBlockBorderWrapper"]:has(> div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"] .md-composer) {
          border-color: var(--md-border); border-radius: 14px; background: var(--md-white); padding: .2rem;
          box-shadow: 0 8px 24px rgb(16 52 59 / 7%);
        }
        main div[data-testid="stVerticalBlockBorderWrapper"]:has(> div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"] .md-evidence) {
          border-color: var(--md-border); border-radius: 10px; background: var(--md-white); box-shadow: none;
        }
        main div[data-testid="stVerticalBlockBorderWrapper"]:has(> div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"] .md-review) {
          border-color: #E3BC64; border-left: 4px solid #D69A22; border-radius: 14px; background: #FFFCF5;
        }
        main div[data-testid="stVerticalBlockBorderWrapper"]:has(> div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"] .md-timeline) {
          border: 0; border-left: 2px solid var(--md-border); border-radius: 0; background: transparent; padding-left: 1rem;
        }
        [data-testid="stChatMessage"] { background: transparent; padding: .8rem 0; }
        [data-testid="stChatMessage"]:has(.md-user-turn) { background: var(--md-mint); border: 1px solid #C3E2D9; border-radius: 12px; padding: .85rem 1rem; margin-left: clamp(1rem, 12vw, 8rem); }
        [data-testid="stChatMessage"]:has(.md-assistant-turn) { max-width: 760px; }
        .md-marker { height: 0; overflow: hidden; }
        .md-brand-name { color: #FFFFFF; font-size: 1.22rem; font-weight: 720; letter-spacing: -.02em; margin-top: .2rem; }
        .md-brand-sub { color: #BFD0CD; font-size: .72rem; letter-spacing: .08em; text-transform: uppercase; }
        .md-kicker { color: var(--md-teal); font-size: .75rem; font-weight: 700; letter-spacing: .09em; text-transform: uppercase; margin-bottom: .35rem; }
        .md-heading-copy { color: var(--md-slate); max-width: 680px; margin-top: -.35rem; margin-bottom: 1.5rem; }
        .md-examples-label { color: #3F5559; font-size: .9rem; font-weight: 700; margin: 1rem 0 .35rem; }
        .md-id { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-weight: 650; overflow-wrap: anywhere; }
        .md-icon { color: var(--md-teal); font-size: 1.1rem; }
        .md-status-pending { display: inline-flex; gap: .4rem; align-items: center; color: var(--md-amber); background: var(--md-amber-bg); border-radius: 999px; padding: .3rem .65rem; font-size: .78rem; font-weight: 700; }
        .md-status-success { display: inline-flex; gap: .4rem; align-items: center; color: var(--md-green); background: var(--md-green-bg); border-radius: 10px; padding: .7rem .85rem; font-weight: 650; }
        .md-status-closed { display: inline-flex; gap: .4rem; align-items: center; color: var(--md-slate); background: #EDF1EF; border-radius: 10px; padding: .7rem .85rem; font-weight: 650; }
        .md-source-title { overflow-wrap: anywhere; }
        code { color: var(--md-ink); background: #EAF0ED; }
        @media (max-width: 760px) {
          [data-testid="stMainBlockContainer"] { padding: 1.25rem 1rem 4rem; }
          [data-testid="stChatMessage"]:has(.md-user-turn) { margin-left: 0; }
          div[data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
          div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] { min-width: min(100%, 240px); }
          [data-testid="stFileUploaderDropzone"] { padding: .65rem; }
          html body [data-testid="stMainBlockContainer"] h1 { font-size: 26px; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def marker(name: str) -> None:
    st.markdown(f'<div class="md-marker {name}" aria-hidden="true"></div>', unsafe_allow_html=True)


def page_heading(title: str, description: str, kicker: str | None = None) -> None:
    if kicker:
        st.markdown(f'<div class="md-kicker">{kicker}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<p class="md-heading-copy">{description}</p>', unsafe_allow_html=True)


apply_brand_theme()


class AnswerStreamError(RuntimeError):
    pass


def new_thread() -> None:
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.messages = []
    st.session_state.draft = None
    st.session_state.ticket_outcome = None
    st.session_state.question = ""
    st.session_state.photo_panel_open = False
    st.session_state.dictation_open = False
    st.session_state.photo_generation = st.session_state.get("photo_generation", 0) + 1


for key, value in {
    "thread_id": str(uuid.uuid4()), "messages": [], "draft": None,
    "ticket_outcome": None, "question": "", "photo_generation": 0,
    "photo_panel_open": False, "dictation_open": False,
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
        payload={"thread_id":st.session_state.thread_id,"query":query,"action":"question","photo_path":photo_ref}
        final=None; metrics={}
        with st.chat_message("user"):
            marker("md-user-turn")
            st.write(query)
            if photo_data:
                st.image(photo_data["bytes"],caption=photo_data["name"],width=180)
        with st.chat_message("assistant"):
            marker("md-assistant-turn")
            answer_slot=st.empty()
            with httpx.stream("POST",f"{api}/turns/stream",json=payload,timeout=240) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line:
                        continue
                    try:
                        event=json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise AnswerStreamError("Événement de réponse illisible") from exc
                    if event.get("type") == "answer":
                        answer_slot.write((event.get("answer") or "")+" ▌")
                    elif event.get("type") == "reset":
                        answer_slot.info("La première sortie était incomplète, nouvelle tentative locale…")
                    elif event.get("type") == "complete":
                        final=event.get("response"); metrics=event.get("metrics") or {}
                    elif event.get("type") == "error":
                        raise AnswerStreamError(event.get("message") or "Flux interrompu")
            if final is None:
                raise AnswerStreamError("Flux interrompu avant la réponse complète")
            answer_slot.empty()
            (st.warning if final.get("status") == "needs_clarification" else st.write)(final.get("answer") or "")
            show_sources(final)
        st.session_state.messages.extend([
            {"role": "user", "text": query, "photo": photo_data},
            {"role": "assistant", **final, "generation_metrics": metrics},
        ])
        st.session_state.clear_question_on_rerun = True
        st.session_state.photo_generation += 1
        return True
    except httpx.HTTPStatusError as exc:
        st.error(f"Demande impossible : {api_error(exc.response)}. Vous pouvez réessayer.")
    except (httpx.RequestError, AnswerStreamError) as exc:
        detail=str(exc).strip()
        suffix=f" ({detail})" if detail else ""
        st.error(f"Réponse interrompue ou service assistant indisponible{suffix}. Votre question et votre photo sont conservées pour réessayer.")
    return False


def show_sources(message: dict) -> None:
    citations = message.get("citations") or []
    incidents = message.get("incident_ids") or []
    if citations or incidents:
        st.markdown("#### Sources")
    for citation in citations:
        document = citation.get("document_name") or citation.get("document_id") or "Manuel"
        label = f"{document} · page {citation.get('page', '—')}"
        identifier = citation.get("figure") or citation.get("evidence_id")
        if identifier:
            label += f" · {identifier}"
        with st.container(border=True):
            marker("md-evidence")
            icon, source = st.columns([1, 11], vertical_alignment="center")
            icon.markdown('<span class="md-icon" aria-hidden="true">▤</span>', unsafe_allow_html=True)
            source.caption(label)
    for incident in incidents:
        with st.container(border=True):
            marker("md-evidence")
            icon, source = st.columns([1, 11], vertical_alignment="center")
            icon.markdown('<span class="md-icon" aria-hidden="true">↺</span>', unsafe_allow_html=True)
            source.caption(f"Intervention {incident}")


def show_messages() -> None:
    for index, message in enumerate(st.session_state.messages):
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                marker("md-user-turn")
                st.write(message["text"])
                if message.get("photo"):
                    st.image(message["photo"]["bytes"], caption=message["photo"]["name"], width=180)
                continue
            marker("md-assistant-turn")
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
        with st.container(border=True):
            marker("md-evidence")
            st.markdown('<div class="md-status-success">✓ Ticket créé</div>', unsafe_allow_html=True)
            st.code((outcome.get("ticket") or {}).get("ticket_id", "identifiant indisponible"), language=None)
    elif outcome and outcome.get("status") == "rejected":
        st.markdown('<div class="md-status-closed">○ Brouillon rejeté</div>', unsafe_allow_html=True)
    draft = st.session_state.draft
    if not draft:
        return
    with st.container(border=True):
        marker("md-review")
        st.markdown('<div class="md-status-pending">◇ Validation humaine requise</div>', unsafe_allow_html=True)
        st.subheader("Ticket à valider")
        st.caption("Vérifiez le contenu exact. L’ouverture de cette surface ne crée aucun ticket.")
        st.caption("ÉQUIPEMENT")
        st.code(draft["equipment_id"], language=None)
        st.caption("TITRE")
        st.write(draft["title"])
        st.caption("DESCRIPTION COMPLÈTE")
        st.write(draft["description"])
        if draft.get("references"):
            st.caption("RÉFÉRENCES")
            for reference in draft["references"]:
                st.code(str(reference), language=None)
        if draft.get("open_tickets"):
            st.caption("TICKETS OUVERTS LIÉS")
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
    brand_mark, brand_name = st.columns([1, 4], vertical_alignment="center")
    brand_mark.image(str(MARK_LIGHT), width=34)
    brand_name.markdown('<div class="md-brand-name">MaintiDoc</div><div class="md-brand-sub">Maintenance SAN</div>', unsafe_allow_html=True)
    st.write("")
    st.radio(
        "Navigation",
        ["Assistant", "Équipement"],
        key="view",
        format_func=lambda item: "✦  Assistant" if item == "Assistant" else "▣  Équipement",
        label_visibility="collapsed",
    )
    if st.button("Nouvelle conversation", use_container_width=True):
        new_thread()
        st.rerun()
    st.divider()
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

if st.session_state.view == "Assistant":
    page_heading(
        "Assistant de maintenance",
        "Interrogez le manuel, joignez une photo si nécessaire et contrôlez les preuves utilisées.",
    )
    show_messages()
    if st.session_state.equipment_context:
        st.info(f"Contexte équipement : {st.session_state.equipment_context}")
    with st.container(border=True):
        marker("md-composer")
        st.text_area(
            "Votre question",
            key="question",
            placeholder="Posez une question sur le manuel ou décrivez un incident…",
        )
        attach, dictate, spacer, send = st.columns([1.55, 1, 3, 1], vertical_alignment="center")
        if attach.button("▧  Joindre une photo", key="open-photo", use_container_width=True):
            st.session_state.photo_panel_open = True
            st.rerun()
        if dictate.button("◉  Dicter", key="toggle-dictation", use_container_width=True):
            st.session_state.dictation_open = not st.session_state.dictation_open
            st.rerun()
        submitted = send.button("Envoyer", type="primary", use_container_width=True)
        photo = None
        if st.session_state.photo_panel_open:
            photo = st.file_uploader(
                "Sélectionner une photo",
                type=["jpg", "jpeg", "png", "webp"],
                key=f"photo-{st.session_state.photo_generation}",
                help="Formats acceptés : JPG, PNG ou WebP.",
            )
            if photo is not None:
                preview, remove = st.columns([4, 2], vertical_alignment="center")
                preview.image(photo.getvalue(), caption=photo.name, width=160)
                if remove.button("Retirer la photo", use_container_width=True):
                    st.session_state.photo_generation += 1
                    st.session_state.photo_panel_open = False
                    st.rerun()
        if st.session_state.dictation_open:
            st.caption("DICTÉE VOCALE")
            audio = st.audio_input("Enregistrement vocal", label_visibility="collapsed")
            if st.button("Transcrire l’enregistrement", disabled=audio is None):
                try:
                    text, language = transcribe(audio.getvalue())
                    if text:
                        st.session_state.question = text
                        st.info(f"Langue détectée : {language}. Le texte reste modifiable.")
                        st.rerun()
                except Exception:
                    st.error("Transcription indisponible. Vous pouvez saisir la question au clavier.")
    if submitted:
        query = st.session_state.question.strip()
        if not query:
            st.warning("Saisissez une question avant l’envoi.")
        else:
            with st.spinner("Traitement de votre demande…"):
                if post_turn(query, photo):
                    st.rerun()
    if not st.session_state.messages:
        st.markdown('<div class="md-examples-label">Exemples de questions</div>', unsafe_allow_html=True)
        st.caption("Un clic envoie immédiatement la question.")
        examples = [
            "Que signifie le voyant orange sur la baie SAN-LAB 2000 ?",
            "Le disque B03 du SAN-LAB-2000 a-t-il déjà eu une pré-alerte ?",
        ]
        for index, example in enumerate(examples):
            if st.button(f"{example}  →", key=f"example-{index}"):
                with st.spinner("Traitement de votre demande…"):
                    if post_turn(example, None):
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
    page_heading(
        "Équipement",
        "Retrouvez les tickets ouverts et l’historique d’intervention d’un équipement SAN.",
    )
    with st.container(border=True):
        marker("md-composer")
        with st.form("equipment-form", border=False):
            lookup, action = st.columns([4, 1], vertical_alignment="bottom")
            equipment = lookup.text_input("Identifiant équipement", key="equipment_query", placeholder="SAN-LAB-2000")
            searched = action.form_submit_button("Rechercher", type="primary", use_container_width=True)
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
        if result["history"] is not None or result["tickets"] is not None:
            st.caption("ÉQUIPEMENT SÉLECTIONNÉ")
            selected_icon, selected_id = st.columns([1, 12], vertical_alignment="center")
            selected_icon.markdown('<span class="md-icon" aria-hidden="true">▣</span>', unsafe_allow_html=True)
            selected_id.code(result["equipment_id"], language=None)
            st.divider()
        if result["tickets"] is not None:
            st.subheader("Tickets ouverts")
            if not result["tickets"]:
                st.info("Aucun ticket ouvert pour cet équipement. Aucun suivi n’est requis actuellement.")
            for ticket in result["tickets"]:
                with st.container(border=True):
                    marker("md-evidence")
                    reference, title = st.columns([2, 7])
                    reference.code(ticket.get("ticket_id", "—"), language=None)
                    title.write(ticket.get("title", "Sans titre"))
                    if ticket.get("status"):
                        title.caption(f"Statut : {ticket['status']}")
        if result["history"] is not None:
            st.subheader("Historique des interventions")
            if not result["history"]:
                st.info("Aucune intervention enregistrée pour cet équipement.")
            for incident in sorted(result["history"], key=lambda item: item.get("occurred_at") or "", reverse=True):
                with st.container(border=True):
                    marker("md-timeline")
                    date, details = st.columns([2, 7])
                    date.caption(incident.get("occurred_at") or "Date inconnue")
                    details.code(incident.get("incident_id", "—"), language=None)
                    details.write(incident.get("summary") or "Description indisponible")
        if result["history"] is not None or result["tickets"] is not None:
            if st.button("Poser une question sur cet équipement"):
                st.session_state.equipment_context = result["equipment_id"]
                st.session_state.question = f"Concernant {result['equipment_id']} : "
                st.session_state.view = "Assistant"
                st.rerun()

st.divider()
st.caption("Une phrase de conversation ne constitue jamais une approbation de ticket.")
