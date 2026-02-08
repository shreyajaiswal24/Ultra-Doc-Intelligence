# Ultra Doc-Intelligence

AI-powered logistics document Q&A system with RAG (Retrieval-Augmented Generation), guardrails, and structured data extraction.

## Links

- **GitHub Repository:** [github.com/shreyajaiswal24/Ultra-Doc-Intelligence](https://github.com/shreyajaiswal24/Ultra-Doc-Intelligence)
- **Hosted UI:** [ultra-doc-intelligence-6s5ttojjymkhjbvucvhsdx.streamlit.app](https://ultra-doc-intelligence-6s5ttojjymkhjbvucvhsdx.streamlit.app/)

## Features

- **Document Upload**: Support for PDF, DOCX, and TXT files
- **Intelligent Q&A**: Ask natural language questions about your documents
- **Confidence Scoring**: Built-in guardrails with transparency about answer reliability
- **Structured Extraction**: Automatically extract shipment data fields (BOL, rates, addresses, etc.)
- **Source Attribution**: See exactly which document sections support each answer

## Architecture

The application runs as a **single unified Streamlit process** suitable for deployment on Streamlit Community Cloud. All backend logic is invoked directly as Python function calls — no separate API server needed.

```
┌─────────────────────────────────────────────────────────────────┐
│                   Unified Streamlit App (app.py)                │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────────┐ │
│  │   Sidebar     │  │   Q&A Tab    │  │   Extraction Tab      │ │
│  │  Upload/Mgmt  │  │  ask_question│  │   extract_data        │ │
│  └──────┬───────┘  └──────┬───────┘  └──────────┬────────────┘ │
│         │                 │                      │              │
│  ┌──────▼─────────────────▼──────────────────────▼────────────┐ │
│  │                  Backend Modules (direct calls)             │ │
│  │  DocumentProcessor  │  RAGEngine  │  StructuredExtractor    │ │
│  └──────┬──────────────┴──────┬─────┴──────────┬──────────────┘ │
│         │                     │                │                │
│  ┌──────▼──────┐  ┌──────────▼─────┐  ┌───────▼──────────────┐ │
│  │  ChromaDB   │  │  Sentence      │  │   Mistral AI API     │ │
│  │  (Vectors)  │  │  Transformers  │  │   (mistral-small)    │ │
│  └─────────────┘  │  (Embeddings)  │  └──────────────────────┘ │
│                   └────────────────┘                            │
└─────────────────────────────────────────────────────────────────┘
```

### Data Flow

1. **Upload**: Document → Parse (PyMuPDF/python-docx) → Chunk (RecursiveTextSplitter) → Embed (all-MiniLM-L6-v2) → Store (ChromaDB)
2. **Q&A**: Question → Embed → Semantic Search → Top-K Retrieval → LLM Generation (Mistral) → Guardrail Validation → Response
3. **Extraction**: Full Text → LLM Extraction (Mistral) → Field Validation → Confidence Scoring → Structured Output

## Tech Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| App Framework | Streamlit | Unified UI + backend in single process |
| Vector DB | ChromaDB | Local vector storage with cosine similarity |
| Embeddings | sentence-transformers | `all-MiniLM-L6-v2` (384 dims, runs locally) |
| LLM | Mistral AI | `mistral-small-latest` for answer generation & extraction |
| Doc Parsing | PyMuPDF + python-docx | PDF, DOCX, TXT support |
| Chunking | LangChain | RecursiveCharacterTextSplitter |
| Validation | Pydantic | Request/response schema validation |

## Quick Start (Run Locally)

### 1. Clone & Install

```bash
git clone https://github.com/shreyajaiswal24/Ultra-Doc-Intelligence.git
cd Ultra-Doc-Intelligence
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure API Key

Create `.streamlit/secrets.toml`:
```toml
MISTRAL_API_KEY = "your_mistral_api_key_here"
```

### 3. Run

```bash
streamlit run app.py
```

The app opens at `http://localhost:8501`.

## Chunking Strategy

- **Method**: `RecursiveCharacterTextSplitter` from LangChain
- **Chunk Size**: 500 characters (configurable via `CHUNK_SIZE` env var)
- **Chunk Overlap**: 50 characters (configurable via `CHUNK_OVERLAP` env var)
- **Separators**: `["\n\n", "\n", ". ", " ", ""]` — splits at paragraph boundaries first, then sentences, then words
- **Rationale**: 500-char chunks are small enough to be semantically focused (improving retrieval precision) while large enough to retain context. The 50-char overlap ensures sentences at chunk boundaries aren't lost.

## Retrieval Method

- **Embedding Model**: `all-MiniLM-L6-v2` (384 dimensions, runs locally — no API calls)
- **Vector Store**: ChromaDB with per-document collections and cosine similarity metric
- **Top-K**: 5 chunks retrieved per query (configurable via `TOP_K_CHUNKS` env var)
- **Distance → Similarity**: ChromaDB returns cosine distance; converted via `similarity = 1 - distance`
- **Answer Generation**: Top-K chunks are formatted with relevance scores and sent to Mistral AI with a strict grounding prompt ("Answer ONLY based on the provided context")

## Guardrails Approach

### Q&A Guardrails (`Guardrails` class)

1. **Refusal Gate**: If the maximum chunk similarity < 0.3, the system refuses to answer entirely ("Not found in document") — prevents hallucination on unrelated questions
2. **Grounded Generation**: The LLM prompt explicitly instructs: "Answer ONLY based on the provided context. If the answer is not in the context, say 'Not found in document.'"
3. **Source Attribution**: Every answer includes the exact source chunks and their similarity scores, enabling user verification
4. **Low-Confidence Warning**: Answers with confidence < 0.5 display a visible warning ("Low confidence — please verify this answer manually")

### Extraction Guardrails (`ExtractionGuardrails` class)

1. **Field-Level Validation**: Each extracted field is checked against the source text for exact or partial matches
2. **Source Snippets**: For each field, the system locates and returns the source text snippet that supports the extraction
3. **Null for Missing**: The extraction prompt explicitly instructs "Use null for fields that are not present" — prevents fabrication

## Confidence Scoring Method

### Q&A Confidence (3-factor weighted score)

```
confidence = 0.4 × retrieval_similarity + 0.3 × chunk_agreement + 0.3 × groundedness
```

| Factor | Weight | How It's Calculated |
|--------|--------|---------------------|
| **Retrieval Similarity** | 40% | Weighted average of top-K chunk similarities (top results weighted more via 1/rank) |
| **Chunk Agreement** | 30% | Fraction of retrieved chunks whose content matches ≥30% of answer terms; single-chunk factual answers (≥60% term match) get a floor of 0.6 |
| **Groundedness** | 30% | Hybrid: 40% phrase-matching (2–3 word sequences in source text) + 60% individual word matching (words >3 chars found in sources) |

**Thresholds:**

| Range | Label | UI Display |
|-------|-------|------------|
| ≥ 0.7 | High confidence | Green indicator |
| 0.5 – 0.7 | Medium confidence | Orange indicator + verify manually |
| < 0.5 | Low confidence | Red indicator + warning message |
| < 0.3 (max similarity) | Refused | "Not found in document" |

### Extraction Confidence

- **Exact match** in source text → 0.95
- **Partial match** (word-level overlap) → 0.5 + 0.4 × (matched words / total words)
- **No match** → 0.3
- **Overall**: Average of all non-null field confidence scores

## Failure Cases & Known Limitations

| Failure Case | Behavior | Reason |
|---|---|---|
| Scanned/image-only PDFs | Rejects with error message | No OCR support — PyMuPDF extracts only text-based PDFs |
| Very long documents (>15K chars) | Extraction truncates; may miss fields at end | Context window limit for extraction prompt |
| Ambiguous questions | May return low-confidence answer | Retrieval pulls multiple weakly-related chunks |
| Multi-document queries | Not supported | Each query targets a single document collection |
| Tables in complex PDFs | May lose formatting | PyMuPDF text extraction doesn't preserve table structure perfectly |
| Non-English documents | Degraded accuracy | Embedding model and LLM are English-optimized |
| Ephemeral storage on Cloud | Data lost on app restart | Streamlit Cloud doesn't persist disk state |
| Cold start latency | ~30-60s on first load | SentenceTransformer model download + initialization |

## Improvement Ideas

1. **OCR Support**: Integrate Tesseract or a cloud OCR service for scanned PDFs
2. **Multi-Document Querying**: Allow cross-document search with document-level ranking
3. **Response Caching**: Cache repeated questions per document to reduce LLM API calls
4. **Table-Aware Parsing**: Use a table extraction library (e.g., Camelot, tabula) for structured PDF tables
5. **Fine-Tuned Extraction**: Train a domain-specific model for logistics field extraction
6. **Batch Upload**: Support uploading and processing multiple documents at once
7. **Export to CSV/Excel**: Allow exporting extracted shipment data
8. **Persistent Cloud Storage**: Use a managed vector DB (Pinecone, Weaviate) for production persistence
9. **Streaming Answers**: Stream LLM responses token-by-token for better UX
10. **User Feedback Loop**: Let users flag incorrect answers to improve retrieval over time

## Project Structure

```
Ultra-Doc-Intelligence/
├── app.py                      # Unified Streamlit app (single entry point)
├── backend/
│   ├── __init__.py
│   ├── document_processor.py   # Parse, chunk, embed, store
│   ├── rag_engine.py           # Retrieval + answer generation
│   ├── extractor.py            # Structured data extraction
│   ├── guardrails.py           # Confidence scoring + validation
│   ├── gemini_client.py        # Mistral AI API client
│   └── models.py               # Pydantic schemas
├── frontend/
│   └── app.py                  # Original frontend (for reference)
├── sample_documents/           # Sample test documents
├── .streamlit/
│   └── config.toml             # Theme + upload config
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Extracted Fields

The extraction module identifies 15 logistics fields:

| Field | Description |
|-------|-------------|
| `shipment_id` | BOL/PRO number or tracking ID |
| `shipper` | Shipping company/sender |
| `consignee` | Receiving party |
| `pickup_datetime` | Pickup date/time |
| `delivery_datetime` | Delivery date/time |
| `equipment_type` | Equipment type (e.g., "53' Dry Van") |
| `mode` | Transport mode (FTL, LTL, Rail, Air) |
| `rate` | Numerical rate |
| `currency` | Currency code (USD, CAD, EUR) |
| `weight` | Weight with unit |
| `carrier_name` | Carrier/trucking company |
| `origin_address` | Full pickup address |
| `destination_address` | Full delivery address |
| `commodity` | Description of goods |
| `special_instructions` | Special handling notes |

## License

MIT License
