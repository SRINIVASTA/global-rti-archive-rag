import glob
import os
import internetarchive as ia
from pdf2image import convert_from_path
from pypdf import PdfReader
import pytesseract


def search_records(collection_id: str, keyword: str, start_date: str, end_date: str, limit: int = 25):
    clauses = [f"collection:{collection_id}"] if collection_id else ["mediatype:texts"]

    if keyword and keyword.upper() != "ALL":
        clauses.append(f'("{keyword}")')
    if start_date and end_date:
        clauses.append(f"date:[{start_date} TO {end_date}]")
    elif start_date:
        clauses.append(f"date:[{start_date} TO 2026-12-31]")

    query = " AND ".join(clauses)
    results = ia.search_items(query, fields=["identifier", "date", "title", "description"])

    items = []
    for idx, item in enumerate(results):
        if idx >= limit:
            break
        items.append(item)
    return query, items


def extract_item_text(item_id: str, base_dir: str = "data_cache", lang: str = "eng"):
    item_dir = os.path.join(base_dir, item_id)
    os.makedirs(item_dir, exist_ok=True)

    ia_item = ia.get_item(item_id)
    ia_item.download(glob_pattern="*", destdir=item_dir, verbose=False, ignore_existing=True)

    pages = []

    # 1. Pre-OCR'd text files (*.txt)
    for tf in glob.glob(os.path.join(item_dir, "**", "*.txt"), recursive=True):
        if not tf.endswith("_files.xml"):
            with open(tf, "r", encoding="utf-8", errors="ignore") as f:
                txt = f.read().strip()
                if txt:
                    pages.append((1, txt))

    # 2. Digital PDF + 3. Tesseract OCR Fallback
    if not pages:
        for pdf_path in glob.glob(os.path.join(item_dir, "**", "*.pdf"), recursive=True):
            reader = PdfReader(pdf_path)
            for p_num, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    pages.append((p_num, txt))

            if not pages:
                for p_num, img in enumerate(convert_from_path(pdf_path, dpi=200), start=1):
                    ocr_txt = pytesseract.image_to_string(img, lang=lang).strip()
                    if ocr_txt:
                        pages.append((p_num, ocr_txt))

    # 4. Official Internet Archive Metadata Fallback
    if not pages:
        meta = ia_item.metadata
        meta_txt = "\n".join(
            f"{k}: {v}"
            for k, v in meta.items()
            if k in {"title", "date", "creator", "subject", "description"}
        )
        if meta_txt.strip():
            pages.append((1, meta_txt))

    return pages
