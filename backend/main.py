"""FastAPI application for Ultra Doc-Intelligence."""

# Fix for older SQLite on Python 3.8 / Ubuntu 20.04
__import__('pysqlite3')
import sys
sys.modules['sqlite3'] = sys.modules.pop('pysqlite3')

import os
import tempfile
import shutil
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from .models import (
    AskRequest, AskResponse,
    ExtractRequest, ExtractResponse,
    UploadResponse, ErrorResponse
)
from .document_processor import DocumentProcessor
from .rag_engine import RAGEngine
from .extractor import StructuredExtractor

# Load environment variables
load_dotenv()

# Validate API key
if not os.getenv("MISTRAL_API_KEY"):
    print("WARNING: MISTRAL_API_KEY not set. Set it in .env file or environment.")

# Initialize FastAPI app
app = FastAPI(
    title="Ultra Doc-Intelligence API",
    description="AI-powered logistics document Q&A with RAG, guardrails, and structured extraction",
    version="1.0.0"
)

# Add CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict this
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize components
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))
TOP_K = int(os.getenv("TOP_K_CHUNKS", "5"))

document_processor = DocumentProcessor(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    persist_directory=CHROMA_PERSIST_DIR
)

rag_engine = RAGEngine(
    persist_directory=CHROMA_PERSIST_DIR,
    top_k=TOP_K
)

extractor = StructuredExtractor()

# Supported file types
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt"}


def get_file_extension(filename: str) -> str:
    """Extract and validate file extension."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {ext}. Supported: {', '.join(SUPPORTED_EXTENSIONS)}"
        )
    return ext.lstrip(".")


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "Ultra Doc-Intelligence API",
        "version": "1.0.0"
    }


@app.get("/documents")
async def list_documents():
    """List all indexed documents."""
    try:
        documents = document_processor.list_documents()
        return {"documents": documents, "count": len(documents)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """
    Upload and process a document.

    Supports PDF, DOCX, and TXT files.
    The document will be parsed, chunked, embedded, and stored for Q&A.
    """
    # Validate file
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    file_type = get_file_extension(file.filename)

    # Save to temp file
    temp_dir = tempfile.mkdtemp()
    temp_path = os.path.join(temp_dir, file.filename)

    try:
        # Write uploaded file to temp location
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Process document
        document_id, chunk_count, _ = document_processor.process_document(
            file_path=temp_path,
            filename=file.filename,
            file_type=file_type
        )

        return UploadResponse(
            document_id=document_id,
            filename=file.filename,
            chunk_count=chunk_count,
            status="success",
            message=f"Document processed successfully. {chunk_count} chunks created."
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")
    finally:
        # Clean up temp files
        shutil.rmtree(temp_dir, ignore_errors=True)


@app.post("/ask", response_model=AskResponse)
async def ask_question(request: AskRequest):
    """
    Ask a question about an uploaded document.

    Uses RAG to retrieve relevant chunks and generate an answer with confidence scoring.
    """
    # Validate document exists
    if not document_processor.document_exists(request.document_id):
        raise HTTPException(
            status_code=404,
            detail=f"Document not found: {request.document_id}"
        )

    # Validate question
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    try:
        response = rag_engine.ask(
            document_id=request.document_id,
            question=request.question
        )
        return response

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process question: {str(e)}")


@app.post("/extract", response_model=ExtractResponse)
async def extract_data(request: ExtractRequest):
    """
    Extract structured shipment data from a document.

    Returns standardized fields like shipment_id, shipper, consignee, etc.
    """
    # Validate document exists
    if not document_processor.document_exists(request.document_id):
        raise HTTPException(
            status_code=404,
            detail=f"Document not found: {request.document_id}"
        )

    try:
        # Get full document text
        full_text = document_processor.get_full_text(request.document_id)

        # Extract structured data
        response = extractor.extract(full_text)
        return response

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Extraction failed: {str(e)}")


@app.delete("/documents/{document_id}")
async def delete_document(document_id: str):
    """Delete a document from the index."""
    if not document_processor.document_exists(document_id):
        raise HTTPException(
            status_code=404,
            detail=f"Document not found: {document_id}"
        )

    try:
        success = document_processor.delete_document(document_id)
        if success:
            return {"status": "success", "message": f"Document {document_id} deleted"}
        else:
            raise HTTPException(status_code=500, detail="Failed to delete document")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Run with: uvicorn backend.main:app --reload
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
