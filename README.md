# 📜 Global Open Government & RTI Archive Explorer

A worldwide civic intelligence and public-records audit platform (`http://localhost:8501`) for **Government Orders (GOs)**, **Gazettes**, and **Right to Information (RTI) Proactive Disclosures**, powered by live Internet Archive SDK ingestion, 4-tier digital + Tesseract OCR extraction (`eng` & `tel`), dual-mode Hybrid RAG (**Without Groq** & **With Groq AI**), custom letterhead PDF reporting, and **PIN-protected Gmail SMTP dispatch**.

## About

**Global Open Government & RTI Archive Explorer** provides an auditable, zero-cost-capable civic research workflow that lets citizens, researchers, and journalists discover, OCR, index, and interrogate public government records across India and worldwide. It runs both in **100% Free Local Hybrid Search Mode** (Dense Semantic + BM25 + Operative-Clause Reranking) and **Groq Cloud AI Mode**, complete with deduplicated Q&A logging, custom ReportLab letterhead PDF generation, and Admin PIN–gated email distribution.

Built and maintained by [@SRINIVASTA](https://github.com/SRINIVASTA), this repository hosts a Streamlit command center (`app.py`), a 4-tier archive & OCR extraction pipeline (`src/archive_client.py`), a hybrid semantic + lexical reranker (`src/rag_engine.py`), custom letterhead PDF rendering (`src/letterhead.py` & `src/pdf_generator.py`), and SMTP distribution (`src/email_service.py`).

<img src="assets/desktop.png">

## Modules in this repo

| Module | Description |
| :--- | :--- |
| `app.py` | Main Streamlit workspace featuring dual-mode RAG toggle (`Without Groq` / `With Groq AI`), worldwide archive search with 10-word previews, persistent document cards with raw OCR text viewer, deduplicated Q&A logging, sidebar PDF/SMTP dispatch with Admin PIN gate, and one-click cache reset. |
| `src/config.py` | Curated directory of worldwide public record collections (`andhra-goir`, `gazetteofindia`, `parliamentofindia`, `indian-government-documents`, `federal-register`, `ukparliament`, `unitednations`, and global public texts). |
| `src/archive_client.py` | Live Internet Archive query builder and 4-layer text extractor: (1) Pre-OCR'd `.txt` files, (2) Digital `pypdf` extraction, (3) `pdf2image` + Tesseract OCR (`eng` / `eng+tel`) for scanned image PDFs, and (4) Official archive metadata fallback. |
| `src/rag_engine.py` | Hybrid retrieval & synthesis engine combining `all-MiniLM-L6-v2` dense embeddings (55%), `BM25Okapi` exact keyword scoring (35%), and administrative operative-clause boosting (10%), paired with extractive local summaries and two-part Groq AI synthesis. |
| `src/letterhead.py` | ReportLab dynamic Page 1 letterhead (`Page1LetterheadBlock`) and repeating page footer (`draw_letterhead_footer`) with auto-cropped `logo.png` & `qr.png`, IST timestamps, and `DejaVuSans` Unicode support. |
| `src/pdf_generator.py` | Multi-page ReportLab PDF builder (`build_rti_pdf_bytes`) compiling extracted record summaries, verbatim citations, and Q&A audit logs onto your branded letterhead. |
| `src/email_service.py` | `EnterpriseEmailService` SMTP pipeline reading `[gmail]` credentials from `st.secrets` to dispatch compiled letterhead PDF briefings to single or comma-separated recipients. |
| `src/theme.py` | Custom dark-mode UI styling (`inject_app_css`) and fixed responsive bottom brand footer (`render_brand_footer`). |

### Architecture & Civic Intelligence Workflow

```mermaid
flowchart TD
    subgraph Discovery_Layer["1. Worldwide Public Archive Discovery"]
        A["Internet Archive Public Collections<br>(AP GOIR, Gazette of India, Federal Register, UN)"] e1@-->|"Collection + Dept/GO + Date Query"| B["archive_client.py<br>search_records()"]
        B e2@-->|"10-Word Summary Table"| C["Interactive Checkbox Selector<br>(st.data_editor)"]
    end

    subgraph Extraction_Layer["2. 4-Tier Document & OCR Extraction Pipeline"]
        C e3@-->|"Selected Record IDs"| D{"extract_item_text()"}
        D e4@-->|"Tier 1"| E["Pre-OCR'd *_djvu.txt"]
        D e5@-->|"Tier 2"| F["Digital PDF (pypdf)"]
        D e6@-->|"Tier 3"| G["Scanned PDF -> Tesseract OCR (eng / tel)"]
        D e7@-->|"Tier 4"| H["Official Archive Metadata Fallback"]
    end

    subgraph Hybrid_RAG_Layer["3. Dual-Mode Hybrid RAG & Reranking Engine"]
        E & F & G & H e8@--> I["rag_engine.py<br>55% Dense Vector + 35% BM25 + 10% Clause Boost"]
        I e9@--> J{"Analysis Engine Radio"}
        J e10@-->|"Without Groq (Zero-API)"| K["Extractive Clause Summary & Ranked Excerpts"]
        J e11@-->|"With Groq AI"| L["Two-Part Grounded Audit & Governance Synthesis"]
    end

    subgraph Export_Layer["4. Branded Letterhead PDF & PIN-Gated SMTP Dispatch"]
        K & L e12@--> M["Deduplicated Session Report<br>(base_report + qa_history)"]
        M e13@--> N["letterhead.py + pdf_generator.py<br>Custom Logo, QR & IST Footer PDF"]
        N e14@--> O["Download Letterhead PDF"]
        N e15@-->|"Admin Dispatch PIN Check"| P["email_service.py<br>Gmail SMTP Distribution"]
    end

    e1@{ animate: true }
    e2@{ animate: true }
    e3@{ animate: true }
    e4@{ animate: true }
    e5@{ animate: true }
    e6@{ animate: true }
    e7@{ animate: true }
    e8@{ animate: true }
    e9@{ animate: true }
    e10@{ animate: true }
    e11@{ animate: true }
    e12@{ animate: true }
    e13@{ animate: true }
    e14@{ animate: true }
    e15@{ animate: true }
```

### Key Capabilities

* **Worldwide Open Government & RTI Coverage:** Search across Andhra Pradesh Government Orders (`andhra-goir`), the Gazette of India (`gazetteofindia`), Parliament of India debates (`parliamentofindia`), US Federal Register (`federal-register`), UK Parliament (`ukparliament`), United Nations (`unitednations`), or all public texts globally.
* **Dual-Mode RAG (Zero-API or Groq Cloud):** Works 100% locally without any API key using `all-MiniLM-L6-v2` + `BM25Okapi` hybrid ranking and rule-based clause extraction, or switches seamlessly to Groq AI for structured two-part record audits.
* **Multilingual Scanned PDF OCR:** Automatically detects scanned image PDFs (such as older 2008–2016 Government Orders) and extracts clean English and Telugu text using Tesseract OCR (`eng+tel`).
* **Branded Letterhead PDF & PIN-Protected Email Dispatch:** Compiles deduplicated audit briefings onto a custom letterhead featuring `logo.png`, `qr.png`, and IST timestamps, and protects SMTP email distribution behind an `admin_pin` stored in `st.secrets`.

## Repository Structure

```text
global-rti-archive-rag/
├── .streamlit/
│   ├── config.toml                  # Streamlit dark theme & server settings
│   └── secrets.toml.example         # Template for Groq, Letterhead & Gmail secrets
├── assets/
│   ├── desktop.png                  # Dashboard preview screenshot
│   ├── logo.png                     # Custom letterhead logo
│   └── qr.png                       # Custom letterhead QR code
├── src/
│   ├── __init__.py                  # Package initializer
│   ├── config.py                    # Worldwide public archive collections
│   ├── archive_client.py            # Internet Archive search, download & 4-tier OCR extractor
│   ├── rag_engine.py                # Hybrid Semantic + BM25 reranker & Groq synthesis
│   ├── letterhead.py                # ReportLab dynamic letterhead & footer components
│   ├── pdf_generator.py             # Multi-page RTI & public records PDF builder
│   ├── email_service.py             # Gmail SMTP distribution service
│   └── theme.py                     # Custom dark-mode CSS & fixed brand footer
├── app.py                           # Main Streamlit web application
├── packages.txt                     # Linux system packages (tesseract-ocr, poppler-utils, fonts-dejavu)
├── requirements.txt                 # Python dependencies
├── .gitignore
└── README.md
```

## Installation & Local Setup

You can clone and run the **Global Open Government & RTI Archive Explorer** locally across Windows, macOS, and Linux:

### 1. Clone the repository

```bash
git clone https://github.com
cd global-rti-archive-rag
```

### 2. Install system OCR & font dependencies

#### Windows
1. Download and install **Tesseract OCR** (UB Mannheim build — select Telugu language data during setup if needed) and **Poppler for Windows**.
2. Add both installation `bin` folders to your Windows **System PATH**.

#### Ubuntu / Debian
```bash
sudo apt-get update && sudo apt-get install -y tesseract-ocr tesseract-ocr-tel poppler-utils fonts-dejavu
```

#### macOS
```bash
brew install tesseract tesseract-lang poppler
```

### 3. Set up Python environment

```bash
# Create virtual environment
python -m venv venv

# Activate on Windows
venv\Scripts\activate

# Activate on macOS / Linux
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 4. Launch the application

```bash
streamlit run app.py
```

Open your browser and navigate to `http://localhost:8501`.

## License

This repository is licensed under the MIT License — Copyright (c) 2026 [SRINIVASTA](https://github.com/SRINIVASTA).

## Disclaimer

This project is intended for public-records research, Right to Information (RTI) proactive disclosure analysis, and civic data formatting. Users are responsible for verifying AI-generated or OCR-extracted text against original official gazettes/orders and complying with applicable data-protection laws; outputs do not constitute formal legal advice.

## ⭐ Support & Contribution

If you clone, test, or build upon this repository, please consider giving it a **Star (⭐)** on GitHub—it helps others discover the project and supports continued development.

* **Found a bug or have an idea?** Open an [Issue](https://github.com).
* **Want to improve the code?** Feel free to **Fork** this repository and submit a Pull Request.

* **Lead Architect & Developer:** [Srinivasta](https://github.com/SRINIVASTA)

### 🌐 Let’s Connect

[![LinkedIn](https://img.shields.io/badge/LinkedIn-0077B5?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/srinivas-t-a-557637119/)
[![Kaggle](https://img.shields.io/badge/Kaggle-20BEFF?style=for-the-badge&logo=kaggle&logoColor=white)](https://www.kaggle.com/srinivasta)
[![Email](https://img.shields.io/badge/Email-D14836?style=for-the-badge&logo=gmail&logoColor=white)](mailto:tasrinivass@gmail.com)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/SRINIVASTA)
[![Website](https://img.shields.io/badge/Website-000000?style=for-the-badge&logo=website&logoColor=white)](https://srinivasta.github.io)

💡 *Engineered with automated data processing logic to bridge the gap between unstructured, degraded public-record scans and structured, verifiable intelligence.*
