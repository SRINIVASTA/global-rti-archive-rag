import os
import tempfile
import pandas as pd
from sentence_transformers import SentenceTransformer
import streamlit as st
from src.archive_client import extract_item_text, search_records
from src.config import GLOBAL_COLLECTIONS
from src.email_service import EnterpriseEmailService
from src.pdf_generator import build_rti_pdf_bytes
from src.rag_engine import (
    answer_with_groq,
    build_chunks,
    get_active_groq_model,
    retrieve_top_chunks,
    summarize_locally,
    summarize_with_groq,
)
from src.theme import inject_app_css, render_brand_footer

st.set_page_config(page_title="Global Open Government & RTI Explorer", layout="wide")
inject_app_css()

st.title("Global Open Government & RTI Archive Explorer")
st.caption("Search, OCR, audit, and distribute public government records worldwide — with or without Groq AI.")

@st.cache_resource
def load_embedder():
    return SentenceTransformer("all-MiniLM-L6-v2")

def short_summary(text, title=""):
    clean = str(text or title)
    for m in ["Abstract:", "Subject:"]:
        if m in clean:
            clean = clean.split(m)[-1]
    words = clean.replace("\n", " ").split()
    return " ".join(words[:10]) + ("..." if len(words) > 10 else "")

def _get_secret(section: str, key: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(section, {}).get(key, default))
    except Exception:
        return default

# --- SIDEBAR: 1. ENGINE RADIO | 2. SEARCH FILTERS | 3. EXPORT & EMAIL ---
with st.sidebar:
    st.header("1. Analysis Engine")
    ai_mode = st.radio(
        "Choose RAG Mode:",
        options=[
            "Without Groq (Free Local Search)",
            "With Groq AI (Smart Summary & Q&A)",
        ],
        index=0,
    )

    groq_api_key = ""
    if "With Groq" in ai_mode:
        try:
            default_key = st.secrets.get("GROQ_API_KEY", "")
        except Exception:
            default_key = ""
        groq_api_key = st.text_input(
            "Groq API Key",
            value=default_key,
            type="password",
            help="Loaded automatically from Streamlit Secrets if set, or paste your gsk_... key.",
        )

    st.divider()
    st.header("2. Search Public Records")
    region = st.selectbox("Archive Region / Collection", list(GLOBAL_COLLECTIONS.keys()))
    keyword = st.text_input("Dept Code / Order No. / Keyword", value="GAD01")
    col1, col2 = st.columns(2)
    start_date = col1.text_input("Start Date", value="2016-01-01")
    end_date = col2.text_input("End Date", value="2016-01-15")
    limit = st.slider("Max Results", 5, 50, 15)
    ocr_lang = st.selectbox("OCR Language", ["eng", "eng+tel"])
    search_btn = st.button("Search Public Records", type="primary", use_container_width=True)

    # --- SECTION 3 IN SIDEBAR: LETTERHEAD PDF EXPORT & EMAIL ---
    if "report_body" in st.session_state and st.session_state["report_body"]:
        st.divider()
        st.header("3. Export & Email Report")

        rep_title = st.text_input("Report Heading", value="RTI & Public Records Audit Briefing")
        pdf_bytes = build_rti_pdf_bytes(rep_title, st.session_state["report_body"])

        st.download_button(
            label="Download Letterhead PDF",
            data=pdf_bytes,
            file_name="RTI_Letterhead_Report.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )

        with st.expander("Distribute via Email (SMTP)", expanded=True):
            # Auto-fill from st.secrets["email"] (or fallback to header.username), allow override if missing
            secret_sender = _get_secret("email", "sender_email") or _get_secret("header", "username")
            secret_pass = _get_secret("email", "app_password") or _get_secret("email", "sender_password")

            sender_email_input = st.text_input(
                "Sender Gmail",
                value=secret_sender,
                placeholder="your.email@gmail.com",
            )
            app_pass_input = st.text_input(
                "Gmail App Password",
                value=secret_pass,
                type="password",
                help="16-character Google App Password (loaded from st.secrets['email'] if set).",
            )
            to_emails = st.text_input(
                "Recipient Email(s)",
                placeholder="recipient1@example.com, recipient2@example.com",
            )
            mail_subj = st.text_input("Email Subject", value=rep_title)
            mail_note = st.text_area(
                "Email Body",
                value="Hello,\n\nPlease find attached the compiled Open Government & RTI Public Records Research Report.",
                height=90,
            )

            if st.button("Send Email Report", use_container_width=True):
                if not sender_email_input.strip() or not app_pass_input.strip():
                    st.error("Please enter Sender Gmail and Gmail App Password (or add them to st.secrets['email']).")
                elif not to_emails.strip():
                    st.warning("Please enter at least one recipient email address.")
                else:
                    tmp_path = None
                    try:
                        with tempfile.NamedTemporaryFile(
                            delete=False, suffix=".pdf", prefix="RTI_Report_"
                        ) as tmp:
                            tmp.write(pdf_bytes)
                            tmp_path = tmp.name

                        sent_count = EnterpriseEmailService.send_report(
                            recipient_string=to_emails,
                            attachment_path=tmp_path,
                            sender_email=sender_email_input.strip(),
                            app_password=app_pass_input.strip(),
                            subject=mail_subj,
                            body=mail_note,
                        )
                        st.success(f"Report sent to {sent_count} recipient(s)!")
                    except Exception as e:
                        st.error(f"Email delivery failed: {e}")
                    finally:
                        if tmp_path and os.path.exists(tmp_path):
                            os.remove(tmp_path)

# --- MAIN AREA STEP 1: SEARCH & 10-WORD PREVIEW ---
if search_btn:
    with st.spinner("Searching public archive..."):
        q, items = search_records(
            GLOBAL_COLLECTIONS[region],
            keyword.strip(),
            start_date.strip(),
            end_date.strip(),
            limit,
        )
    st.session_state["query"] = q
    st.session_state["results"] = [
        {
            "Select": False,
            "Date": str(it.get("date", ""))[:10],
            "Record_ID": it.get("identifier"),
            "Summary (10 Words)": short_summary(it.get("description"), it.get("title")),
        }
        for it in items
    ]

if "results" in st.session_state and st.session_state["results"]:
    st.caption(f"Archive Query: `{st.session_state['query']}`")
    edited_df = st.data_editor(
        pd.DataFrame(st.session_state["results"]),
        column_config={"Select": st.column_config.CheckboxColumn(required=True)},
        disabled=["Date", "Record_ID", "Summary (10 Words)"],
        use_container_width=True,
        hide_index=True,
    )

    selected_ids = edited_df[edited_df["Select"]]["Record_ID"].tolist()
    use_groq = "With Groq" in ai_mode

    # --- MAIN AREA STEP 2: EXTRACT, SUMMARIZE & INDEX SELECTED ---
    if st.button(f"Extract & Index ({len(selected_ids)} Selected)", disabled=not selected_ids):
        if use_groq and not groq_api_key:
            st.error("Enter a Groq API Key in the sidebar or switch to 'Without Groq (Free Local Search)'.")
            st.stop()

        active_model = get_active_groq_model(groq_api_key) if use_groq else None
        all_chunks = []
        report_sections = []

        for rid in selected_ids:
            with st.spinner(f"Extracting & reading {rid}..."):
                pages = extract_item_text(rid, lang=ocr_lang)
                full_txt = "\n\n".join(f"--- Page {p} ---\n{t}" for p, t in pages)

                with st.expander(f"Document: {rid}", expanded=True):
                    if use_groq:
                        summary_md = summarize_with_groq(full_txt, groq_api_key, active_model)
                        st.markdown(summary_md)
                        report_sections.append(f"RECORD: {rid}\n{summary_md}\n")
                        with st.expander("View Raw Extracted / OCR Text"):
                            st.text(full_txt[:8000])
                    else:
                        local_summary = summarize_locally(full_txt)
                        st.markdown(local_summary)
                        report_sections.append(f"RECORD: {rid}\n{local_summary}\n")
                        with st.expander("View Raw Extracted / OCR Text"):
                            st.text(full_txt[:8000])

                    st.download_button(
                        label=f"Download Raw Text ({rid}.txt)",
                        data=full_txt,
                        file_name=f"{rid}.txt",
                        mime="text/plain",
                        key=f"dl_{rid}",
                    )

                all_chunks.extend(build_chunks(rid, pages))

        if all_chunks:
            embedder = load_embedder()
            st.session_state["chunks"] = all_chunks
            st.session_state["embeddings"] = embedder.encode(
                [c["text"] for c in all_chunks], normalize_embeddings=True
            )
            st.session_state["active_model"] = active_model
            st.session_state["report_body"] = "\n" + ("=" * 50) + "\n".join(report_sections)
            st.success(f"Indexed {len(all_chunks)} searchable chunks across {len(selected_ids)} document(s)!")
            st.rerun()

# --- MAIN AREA STEP 3: INTERACTIVE Q&A (WORKS WITH OR WITHOUT GROQ) ---
if "chunks" in st.session_state and st.session_state["chunks"]:
    st.divider()
    st.subheader("Ask Questions Across Selected Records")
    user_q = st.text_input("Enter your question or search phrase:")

    if user_q:
        embedder = load_embedder()
        retrieved = retrieve_top_chunks(
            user_q,
            st.session_state["chunks"],
            st.session_state["embeddings"],
            embedder,
            top_k=4,
        )

        if "With Groq" in ai_mode and groq_api_key:
            model = st.session_state.get("active_model") or get_active_groq_model(groq_api_key)
            ans_md = answer_with_groq(user_q, retrieved, groq_api_key, model)
            st.markdown("### Groq AI Answer")
            st.markdown(ans_md)
            st.session_state["report_body"] += f"\n\nQ: {user_q}\nA: {ans_md}"
            with st.expander("View Source Excerpts"):
                for r, score in retrieved:
                    st.markdown(f"**{r['source']} (Page {r['page']})** — Relevance: `{score:.2f}`")
                    st.write(r["text"])
        else:
            st.markdown("### Top Matching Clauses (Local Semantic Search)")
            local_hits = []
            for rank, (r, score) in enumerate(retrieved, start=1):
                st.markdown(f"**[{rank}] {r['source']} — Page {r['page']}** (Relevance: `{score:.2f}`)")
                st.info(r["text"])
                local_hits.append(f"[{rank}] {r['source']} (p.{r['page']}): {r['text']}")
            st.session_state["report_body"] += f"\n\nSearch: {user_q}\n" + "\n\n".join(local_hits)

render_brand_footer()
