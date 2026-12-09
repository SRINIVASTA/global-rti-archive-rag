from groq import Groq
import numpy as np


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


def retrieve_top_chunks(question: str, chunks: list[dict], embeddings: np.ndarray, embedder, top_k: int = 4):
    q_emb = embedder.encode([question], normalize_embeddings=True)[0]
    scores = np.dot(embeddings, q_emb)
    top_idx = np.argsort(scores)[::-1][:top_k]
    return [(chunks[i], float(scores[i])) for i in top_idx]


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
                "content": "Answer strictly from the provided government record excerpts and cite Record ID and page number.",
            },
            {"role": "user", "content": f"Excerpts:\n{context}\n\nQuestion: {question}"},
        ],
    )
    return res.choices[0].message.content
