# Ultra Doc-Intelligence

AI-powered logistics document Q&A system with RAG (Retrieval-Augmented Generation), guardrails, and structured data extraction.

## Features

- **Document Upload**: Support for PDF, DOCX, and TXT files
- **Intelligent Q&A**: Ask natural language questions about your documents
- **Confidence Scoring**: Built-in guardrails with transparency about answer reliability
- **Structured Extraction**: Automatically extract shipment data fields (BOL, rates, addresses, etc.)
- **Source Attribution**: See exactly which document sections support each answer

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Streamlit Frontend                        │
│                    (Upload, Q&A, Extraction UI)                  │
└─────────────────────────────┬───────────────────────────────────┘
                              │ HTTP/REST
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                         FastAPI Backend                          │
├─────────────────────────────────────────────────────────────────┤
│  /upload     │  /ask           │  /extract                      │
│  Parse →     │  Embed Query →  │  Full Doc →                    │
│  Chunk →     │  Retrieve →     │  Claude Extraction →           │
│  Embed →     │  Generate →     │  Validate                      │
│  Store       │  Validate       │                                 │
└──────┬───────┴────────┬────────┴────────────────────────────────┘
       │                │
       ▼                ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────────────────────┐
│   ChromaDB   │  │  Sentence    │  │      Claude 3.5 Sonnet       │
│  (Vectors)   │  │ Transformers │  │   (Answer Gen + Extraction)  │
│              │  │ (Embeddings) │  │                              │
└──────────────┘  └──────────────┘  └──────────────────────────────┘
```

## Tech Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| Backend | FastAPI | REST API with async support |
| Vector DB | ChromaDB | Local vector storage with persistence |
| Embeddings | sentence-transformers | `all-MiniLM-L6-v2` (384 dims, local) |
| LLM | Google Gemini 1.5 Flash | Answer generation & extraction (free tier) |
| Doc Parsing | PyMuPDF + python-docx | PDF/DOCX/TXT support |
| Chunking | LangChain | RecursiveTextSplitter |
| Frontend | Streamlit | Interactive web UI |

## Quick Start

### 1. Install Dependencies

```bash
cd ultra-doc-intelligence
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure API Key

```bash
cp .env.example .env
# Edit .env and add your Google Gemini API key
# Get free key at: https://makersuite.google.com/app/apikey
```

### 3. Start the Backend

```bash
uvicorn backend.main:app --reload
```

The API will be available at `http://localhost:8000`

### 4. Start the Frontend

```bash
streamlit run frontend/app.py
```

The UI will open at `http://localhost:8501`

## API Endpoints

### `POST /upload`
Upload and process a document.

```bash
curl -X POST "http://localhost:8000/upload" \
  -F "file=@sample_bol.pdf"
```

Response:
```json
{
  "document_id": "sample_bol_a1b2c3d4",
  "filename": "sample_bol.pdf",
  "chunk_count": 12,
  "status": "success"
}
```

### `POST /ask`
Ask a question about an uploaded document.

```bash
curl -X POST "http://localhost:8000/ask" \
  -H "Content-Type: application/json" \
  -d '{"document_id": "sample_bol_a1b2c3d4", "question": "What is the carrier rate?"}'
```

Response:
```json
{
  "answer": "The carrier rate is $2,500.00 USD for this shipment.",
  "sources": [
    {
      "text": "Rate: $2,500.00 USD...",
      "similarity": 0.89,
      "chunk_index": 3
    }
  ],
  "confidence": 0.85,
  "warning": null
}
```

### `POST /extract`
Extract structured shipment data.

```bash
curl -X POST "http://localhost:8000/extract" \
  -H "Content-Type: application/json" \
  -d '{"document_id": "sample_bol_a1b2c3d4"}'
```

Response:
```json
{
  "shipment_data": {
    "shipment_id": "BOL-2024-001234",
    "shipper": "ABC Logistics",
    "consignee": "XYZ Warehouse",
    "rate": 2500.00,
    "currency": "USD",
    ...
  },
  "field_confidences": [...],
  "overall_confidence": 0.82
}
```

### `GET /documents`
List all indexed documents.

### `DELETE /documents/{document_id}`
Delete a document from the index.

## Guardrails & Confidence Scoring

The system uses a multi-factor confidence score:

```
confidence = (
    0.4 × retrieval_similarity +    # How well chunks match the query
    0.3 × chunk_agreement +         # Do multiple chunks support the answer?
    0.3 × answer_groundedness       # Is answer text found in sources?
)
```

**Thresholds:**
- `confidence ≥ 0.7`: High confidence (green)
- `0.5 ≤ confidence < 0.7`: Medium confidence (yellow) - verify manually
- `confidence < 0.5`: Low confidence (red) - warning displayed
- `max_similarity < 0.3`: Refuses to answer ("Not found in document")

## Project Structure

```
ultra-doc-intelligence/
├── backend/
│   ├── __init__.py
│   ├── main.py              # FastAPI app + endpoints
│   ├── document_processor.py # Parse, chunk, embed, store
│   ├── rag_engine.py        # Retrieval + answer generation
│   ├── extractor.py         # Structured data extraction
│   ├── guardrails.py        # Confidence scoring + validation
│   └── models.py            # Pydantic schemas
├── frontend/
│   └── app.py               # Streamlit UI
├── chroma_db/               # Vector database (auto-created)
├── requirements.txt
├── .env.example
└── README.md
```

## Configuration

Environment variables (`.env`):

```bash
GEMINI_API_KEY=your_key_here
CHUNK_SIZE=500          # Characters per chunk
CHUNK_OVERLAP=50        # Overlap between chunks
TOP_K_CHUNKS=5          # Number of chunks to retrieve
CHROMA_PERSIST_DIR=./chroma_db
```

## Extracted Fields

The extraction endpoint identifies these logistics fields:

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

## Limitations & Future Improvements

### Current Limitations
- No OCR support for scanned PDFs
- Single document queries only
- No caching of repeated questions
- Maximum document size ~15K characters for extraction

### Potential Improvements
- Add OCR with Tesseract or cloud OCR
- Multi-document querying
- Response caching with Redis
- Async processing for large files
- Fine-tuned extraction model
- Batch document upload
- Export extracted data to CSV/Excel

## Testing

### Unit Test: Document Upload
```bash
curl -X POST "http://localhost:8000/upload" -F "file=@test.pdf"
# Verify: chunk_count > 0
```

### RAG Test: Grounded Answer
```bash
curl -X POST "http://localhost:8000/ask" \
  -H "Content-Type: application/json" \
  -d '{"document_id": "YOUR_DOC_ID", "question": "What is the rate?"}'
# Verify: answer references document content, sources provided
```

### Guardrail Test: Unrelated Question
```bash
curl -X POST "http://localhost:8000/ask" \
  -H "Content-Type: application/json" \
  -d '{"document_id": "YOUR_DOC_ID", "question": "What is the weather today?"}'
# Verify: "Not found in document" response
```

### Extraction Test
```bash
curl -X POST "http://localhost:8000/extract" \
  -H "Content-Type: application/json" \
  -d '{"document_id": "YOUR_DOC_ID"}'
# Verify: JSON with shipment fields
```

## License

MIT License
