import hmac
import os
import shutil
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

def _compile_full_report() -> str:
    """Build clean, deduplicated report text from extracted summaries + unique Q&As."""
    base = st.session_state.get("base_report", "")
    qa_dict = st.session_state.get("qa_history", {})
    if not qa_dict:
        return base
    qa_blocks = [f"Q: {q}\nA: {a}" for q, a in qa_dict.items()]
    return base + "\n\n" + ("=" * 50) + "\n\n" + "\n\n".join(qa_blocks)

def _verify_admin_pin(entered_pin: str) -> bool:
    """Verify entered Admin Dispatch PIN against st.secrets['gmail']['admin_pin'] or st.secrets['admin_pin']."""
    try:
        expected_pin = str(
            st.secrets.get("gmail", {}).get("admin_pin")
            or st.secrets.get("admin_pin", "")
        ).strip()
    except Exception:
        expected_pin = ""

    if not expected_pin:
        return False
    return hmac.compare_digest(entered_pin.strip(), expected_pin)

# --- SIDEBAR: 1. ENGINE | 2. SEARCH | 3. EXPORT & EMAIL | 4. CLEAR CACHE ---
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

    # --- SECTION 3 IN SIDEBAR: LETTERHEAD PDF EXPORT & PIN-PROTECTED EMAIL ---
    if "base_report" in st.session_state and st.session_state["base_report"]:
        st.divider()
        st.header("3. Export & Email Report")

        rep_title = st.text_input("Report Heading", value="RTI & Public Records Audit Briefing")
        full_report_text = _compile_full_report()
        pdf_bytes = build_rti_pdf_bytes(rep_title, full_report_text)

        st.download_button(
            label="Download Letterhead PDF",
            data=pdf_bytes,
            file_name="RTI_Letterhead_Report.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )

        with st.expander("Distribute via Email (SMTP)", expanded=True):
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
            admin_pin_input = st.text_input(
                "Admin Dispatch PIN",
                type="password",
                placeholder="Enter Admin PIN to authorize email",
            )

            if st.button("Send Email Report", use_container_width=True):
                if not admin_pin_input.strip():
                    st.error("Admin Dispatch PIN is required to send emails.")
                elif not _verify_admin_pin(admin_pin_input):
                    st.error("Invalid Admin Dispatch PIN. Email dispatch blocked.")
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
                            subject=mail_subj,
                            body=mail_note,
                        )
                        st.success(f"Report sent to {sent_count} recipient(s)!")
                    except Exception as e:
                        st.error(f"Email delivery failed: {e}")
                    finally:
                        if tmp_path and os.path.exists(tmp_path):
                            os.remove(tmp_path)

    # --- SECTION 4 IN SIDEBAR: CLEAR CACHE & RESET ---
    st.divider()
    if st.button("Clear Cache & Reset Session", use_container_width=True):
        st.cache_data.clear()
        st.cache_resource.clear()
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        if os.path.exists("data_cache"):
            shutil.rmtree("data_cache", ignore_errors=True)
        st.rerun()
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

    # --- MAIN AREA STEP 2: EXTRACT, SUMMARIZE & STORE IN SESSION STATE ---
    if st.button(f"Extract & Index ({len(selected_ids)} Selected)", disabled=not selected_ids):
        if use_groq and not groq_api_key:
            st.error("Enter a Groq API Key in the sidebar or switch to 'Without Groq (Free Local Search)'.")
            st.stop()

        active_model = get_active_groq_model(groq_api_key) if use_groq else None
        all_chunks = []
        report_sections = []
        extracted_docs = []

        for rid in selected_ids:
            with st.spinner(f"Extracting & reading {rid}..."):
                pages = extract_item_text(rid, lang=ocr_lang)
                full_txt = "\n\n".join(f"--- Page {p} ---\n{t}" for p, t in pages)

                if use_groq:
                    summary_md = summarize_with_groq(full_txt, groq_api_key, active_model)
                else:
                    summary_md = summarize_locally(full_txt)

                report_sections.append(f"RECORD: {rid}\n{summary_md}\n")
                extracted_docs.append({
                    "rid": rid,
                    "summary": summary_md,
                    "full_txt": full_txt,
                })
                all_chunks.extend(build_chunks(rid, pages))

        if all_chunks:
            embedder = load_embedder()
            st.session_state["chunks"] = all_chunks
            st.session_state["embeddings"] = embedder.encode(
                [c["text"] for c in all_chunks], normalize_embeddings=True
            )
            st.session_state["active_model"] = active_model
            st.session_state["extracted_docs"] = extracted_docs
            st.session_state["base_report"] = "\n" + ("=" * 50) + "\n".join(report_sections)
            st.session_state["qa_history"] = {}
            st.rerun()

# --- PERSISTENT DISPLAY OF EXTRACTED SUMMARIES & RAW TEXT ---
if "extracted_docs" in st.session_state and st.session_state["extracted_docs"]:
    st.success(
        f"Indexed {len(st.session_state['chunks'])} searchable chunks across "
        f"{len(st.session_state['extracted_docs'])} document(s)!"
    )
    for doc in st.session_state["extracted_docs"]:
        rid = doc["rid"]
        with st.expander(f"Document: {rid}", expanded=True):
            st.markdown(doc["summary"])

            col_dl, col_chk = st.columns([1, 2])
            with col_dl:
                st.download_button(
                    label=f"Download Raw Text ({rid}.txt)",
                    data=doc["full_txt"],
                    file_name=f"{rid}.txt",
                    mime="text/plain",
                    key=f"dl_{rid}",
                )
            with col_chk:
                show_raw = st.checkbox("View Raw Extracted / OCR Text", key=f"raw_chk_{rid}")

            if show_raw:
                st.text_area(
                    label=f"Full Extracted Text — {rid}",
                    value=doc["full_txt"],
                    height=300,
                    key=f"raw_area_{rid}",
                )

# --- MAIN AREA STEP 3: INTERACTIVE Q&A (DEDUPLICATED FOR PDF EXPORT) ---
if "chunks" in st.session_state and st.session_state["chunks"]:
    st.divider()
    st.subheader("Ask Questions Across Selected Records")
    user_q = st.text_input("Enter your question or search phrase:")

    if user_q:
        clean_q = user_q.strip()
        embedder = load_embedder()
        retrieved = retrieve_top_chunks(
            clean_q,
            st.session_state["chunks"],
            st.session_state["embeddings"],
            embedder,
            top_k=4,
        )

        if "With Groq" in ai_mode and groq_api_key:
            model = st.session_state.get("active_model") or get_active_groq_model(groq_api_key)
            ans_md = answer_with_groq(clean_q, retrieved, groq_api_key, model)
            st.markdown("### Groq AI Answer")
            st.markdown(ans_md)
            st.session_state.setdefault("qa_history", {})[clean_q] = ans_md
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
            st.session_state.setdefault("qa_history", {})[clean_q] = "\n\n".join(local_hits)

render_brand_footer()
