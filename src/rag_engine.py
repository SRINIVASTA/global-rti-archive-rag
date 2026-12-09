import re
from groq import Groq
import numpy as np
from rank_bm25 import BM25Okapi


def build_chunks(item_id: str, pages: list[tuple[int, str]], chunk_size: int = 800, overlap: int = 100):
    chunks = []
    step = chunk_size - overlap
    for page_num, text in pages:
        for i in range(0, len(text), step):
            chunks.append({
                "source": item_id,
                "page": page_num,
                "text": text[i : i + chunk_size],
            })
    return chunks


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def retrieve_top_chunks(question: str, chunks: list[dict], embeddings: np.ndarray, embedder, top_k: int = 4):
    """Hybrid Reranker: 55% Dense Semantic + 35% BM25 Exact Keyword + 10% Operative-Clause Boost."""
    if not chunks:
        return []

    # 1. Dense Semantic Similarity (normalized 0..1)
    q_emb = embedder.encode([question], normalize_embeddings=True)[0]
    sem_scores = np.clip(np.dot(embeddings, q_emb), 0.0, 1.0)

    # 2. BM25 Exact Keyword Score (normalized 0..1)
    tokenized_corpus = [_tokenize(c["text"]) for c in chunks]
    bm25 = BM25Okapi(tokenized_corpus)
    raw_bm25 = np.array(bm25.get_scores(_tokenize(question)), dtype=float)
    max_bm25 = raw_bm25.max()
    bm25_scores = (raw_bm25 / max_bm25) if max_bm25 > 0 else np.zeros_like(raw_bm25)

    # 3. Operative-Clause Boost (prioritizes main order/subject over long name tables)
    priority_terms = ("order", "subject", "abstract", "hereby", "sanction", "committee", "act,", "government")
    boost_scores = np.array([
        0.10 if any(term in c["text"].lower() for term in priority_terms) else 0.0
        for c in chunks
    ])

    # Weighted Hybrid Final Score
    final_scores = (0.55 * sem_scores) + (0.35 * bm25_scores) + boost_scores
    top_idx = np.argsort(final_scores)[::-1][:top_k]
    return [(chunks[i], float(final_scores[i])) for i in top_idx]


def summarize_locally(full_text: str) -> str:
    """Rule-based extractive summary for 'Without Groq' mode (zero API keys required)."""
    lines = [ln.strip() for ln in full_text.splitlines() if ln.strip()]
    joined = " ".join(lines)

    go_match = re.search(
        r"(G\.O\.[A-Za-z\.]+No\.?\s*\d+[^\n,]*|Order\s*No\.?\s*[\w\(\)/-]+)",
        joined,
        re.IGNORECASE,
    )
    go_num = go_match.group(0) if go_match else "Not explicitly detected in OCR"

    subj_match = re.search(
        r"(?:Sub|Subject|Abstract)\s*[:\-–]\s*(.{20,300}?)(?:\s+Ref|\s+Read|\s+ORDER|\n)",
        joined,
        re.IGNORECASE,
    )
    subject = subj_match.group(1).strip() if subj_match else (lines[1] if len(lines) > 1 else lines[0][:200])

    order_match = re.search(
        r"(?:ORDER|O\s*R\s*D\s*E\s*R)\s*[:\-–]?\s*(.{40,550}?)(?:Provided|Encl|To\s+The|\Z)",
        joined,
        re.IGNORECASE,
    )
    operative_order = order_match.group(1).strip() if order_match else joined[:450]

    amounts = re.findall(r"(?:Rs\.?|INR)\s*[\d,\.]+\s*(?:lakhs?|crores?|/-)?", joined, re.IGNORECASE)
    acts = re.findall(r"[A-Z][A-Za-z\s]+Act,\s*\d{4}", joined)

    summary_lines = [
        f"- **Order / Reference:** {go_num}",
        f"- **Subject / Purpose:** {subject}",
        f"- **Main Operative Order:** {operative_order}...",
    ]
    if amounts:
        summary_lines.append(f"- **Amounts Mentioned:** {', '.join(dict.fromkeys(amounts[:5]))}")
    if acts:
        summary_lines.append(f"- **Statutes / Acts Cited:** {', '.join(dict.fromkeys(acts[:3]))}")

    return "\n".join(summary_lines)


def get_active_groq_model(api_key: str) -> str:
    client = Groq(api_key=api_key)
    models = [
        m.id
        for m in client.models.list().data
        if "whisper" not in m.id.lower() and "guard" not in m.id.lower() and "tts" not in m.id.lower()
    ]
    preferred = ["llama-3.1-8b-instant", "meta-llama/llama-4-scout-17b-16e-instruct", "openai/gpt-oss-120b"]
    return next((m for m in preferred if m in models), models[0])


def summarize_with_groq(full_text: str, api_key: str, model: str) -> str:
    client = Groq(api_key=api_key)
    res = client.chat.completions.create(
        model=model,
        temperature=0.1,
        messages=[
            {
                "role": "system",
                "content": (
                    "Summarize this public government record in 4 concise bullet points: "
                    "(1) Order/Document Number & Date, (2) Main Purpose, "
                    "(3) Key Decision or Sanction Amount, and (4) Officials/Departments/Locations affected."
                ),
            },
            {"role": "user", "content": full_text[:12000]},
        ],
    )
    return res.choices[0].message.content


def answer_with_groq(question: str, retrieved: list[tuple[dict, float]], api_key: str, model: str) -> str:
    context = "\n\n".join(f"[Source: {r['source']} | Page {r['page']}]\n{r['text']}" for r, _ in retrieved)
    client = Groq(api_key=api_key)
    res = client.chat.completions.create(
        model=model,
        temperature=0.1,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a public records and RTI audit assistant. Structure your answer in two clear parts:\n"
                    "1. **What the Record States:** Answer strictly from the provided excerpts, citing Record ID and page number, "
                    "and explicitly highlight any 'relaxation of rules' or exceptions granted.\n"
                    "2. **Governance & Regulatory Context:** Briefly explain the standard administrative or merit principles "
                    "(such as entrance-exam merit, standing committee rules, or RTI transparency) relevant to the user's question, "
                    "without declaring a formal legal verdict."
                ),
            },
            {"role": "user", "content": f"Excerpts:\n{context}\n\nQuestion: {question}"},
        ],
    )
    return res.choices[0].message.content
