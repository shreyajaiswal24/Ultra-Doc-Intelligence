"""Document parsing, chunking, embedding, and storage."""

import os
import uuid
import hashlib
from pathlib import Path
from typing import Optional, List, Tuple

import fitz  # PyMuPDF
from docx import Document
from sentence_transformers import SentenceTransformer
from langchain_text_splitters import RecursiveCharacterTextSplitter
import chromadb
from chromadb.config import Settings


class DocumentProcessor:
    """Handles document parsing, chunking, embedding, and vector storage."""

    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        persist_directory: str = "./chroma_db"
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.persist_directory = persist_directory

        # Initialize embedding model (runs locally)
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')

        # Initialize ChromaDB with persistence
        self.chroma_client = chromadb.PersistentClient(path=persist_directory)

        # Initialize text splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )

    def parse_document(self, file_path: str, file_type: str) -> str:
        """Parse document based on file type and extract text."""
        file_type = file_type.lower()

        if file_type == "pdf":
            return self._parse_pdf(file_path)
        elif file_type in ["docx", "doc"]:
            return self._parse_docx(file_path)
        elif file_type == "txt":
            return self._parse_txt(file_path)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")

    def _parse_pdf(self, file_path: str) -> str:
        """Extract text from PDF using PyMuPDF."""
        text_parts = []
        try:
            doc = fitz.open(file_path)
            for page_num, page in enumerate(doc):
                page_text = page.get_text()
                if page_text.strip():
                    text_parts.append(f"[Page {page_num + 1}]\n{page_text}")
            doc.close()

            full_text = "\n\n".join(text_parts)
            if not full_text.strip():
                raise ValueError("PDF appears to be scanned or contains no extractable text. OCR not supported in this version.")
            return full_text
        except Exception as e:
            if "scanned" in str(e).lower() or "no extractable text" in str(e).lower():
                raise
            raise ValueError(f"Failed to parse PDF: {str(e)}")

    def _parse_docx(self, file_path: str) -> str:
        """Extract text from DOCX using python-docx."""
        try:
            doc = Document(file_path)
            text_parts = []

            for para in doc.paragraphs:
                if para.text.strip():
                    # Preserve heading styles
                    if para.style.name.startswith('Heading'):
                        text_parts.append(f"\n## {para.text}\n")
                    else:
                        text_parts.append(para.text)

            # Also extract text from tables
            for table in doc.tables:
                table_text = []
                for row in table.rows:
                    row_text = [cell.text.strip() for cell in row.cells]
                    table_text.append(" | ".join(row_text))
                if table_text:
                    text_parts.append("\n[Table]\n" + "\n".join(table_text) + "\n")

            full_text = "\n".join(text_parts)
            if not full_text.strip():
                raise ValueError("Document appears to be empty.")
            return full_text
        except Exception as e:
            raise ValueError(f"Failed to parse DOCX: {str(e)}")

    def _parse_txt(self, file_path: str) -> str:
        """Read plain text file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
            if not text.strip():
                raise ValueError("Text file is empty.")
            return text
        except UnicodeDecodeError:
            # Try with different encoding
            with open(file_path, 'r', encoding='latin-1') as f:
                text = f.read()
            if not text.strip():
                raise ValueError("Text file is empty.")
            return text

    def chunk_text(self, text: str) -> List[str]:
        """Split text into overlapping chunks."""
        chunks = self.text_splitter.split_text(text)
        return chunks

    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for a list of texts."""
        embeddings = self.embedding_model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist()

    def generate_document_id(self, filename: str, content: str) -> str:
        """Generate a unique document ID based on filename and content hash."""
        import re
        content_hash = hashlib.md5(content.encode()).hexdigest()[:8]
        safe_filename = "".join(c for c in filename if c.isalnum() or c in "._-")[:32]
        # Replace consecutive periods (ChromaDB doesn't allow them)
        safe_filename = re.sub(r'\.{2,}', '.', safe_filename)
        # Ensure it starts and ends with alphanumeric
        safe_filename = safe_filename.strip("._-")
        doc_id = f"{safe_filename}_{content_hash}"
        # Final safety: ensure 3-63 chars
        if len(doc_id) < 3:
            doc_id = "doc_" + content_hash
        return doc_id[:63]

    def store_document(
        self,
        document_id: str,
        chunks: List[str],
        embeddings: List[List[float]],
        metadata: Optional[dict] = None
    ) -> int:
        """Store document chunks and embeddings in ChromaDB."""
        # Get or create collection for this document
        collection = self.chroma_client.get_or_create_collection(
            name=document_id,
            metadata={"hnsw:space": "cosine"}
        )

        # Clear existing data if re-uploading
        existing = collection.count()
        if existing > 0:
            collection.delete(where={})

        # Prepare data for insertion
        ids = [f"{document_id}_chunk_{i}" for i in range(len(chunks))]
        metadatas = [
            {
                "chunk_index": i,
                "document_id": document_id,
                **(metadata or {})
            }
            for i in range(len(chunks))
        ]

        # Add to collection
        collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=chunks,
            metadatas=metadatas
        )

        return len(chunks)

    def process_document(
        self,
        file_path: str,
        filename: str,
        file_type: str
    ) -> Tuple[str, int, str]:
        """
        Full pipeline: parse → chunk → embed → store.
        Returns: (document_id, chunk_count, full_text)
        """
        # Parse document
        text = self.parse_document(file_path, file_type)

        # Generate document ID
        document_id = self.generate_document_id(filename, text)

        # Chunk text
        chunks = self.chunk_text(text)

        if not chunks:
            raise ValueError("Document produced no chunks after processing.")

        # Generate embeddings
        embeddings = self.generate_embeddings(chunks)

        # Store in vector database
        chunk_count = self.store_document(
            document_id=document_id,
            chunks=chunks,
            embeddings=embeddings,
            metadata={"filename": filename, "file_type": file_type}
        )

        return document_id, chunk_count, text

    def get_full_text(self, document_id: str) -> str:
        """Retrieve and concatenate all chunks to get full document text."""
        try:
            collection = self.chroma_client.get_collection(name=document_id)
            results = collection.get(include=["documents", "metadatas"])

            # Sort by chunk index and concatenate
            chunks_with_index = list(zip(
                results["documents"],
                [m["chunk_index"] for m in results["metadatas"]]
            ))
            chunks_with_index.sort(key=lambda x: x[1])

            return "\n\n".join([chunk for chunk, _ in chunks_with_index])
        except Exception as e:
            raise ValueError(f"Document not found: {document_id}")

    def document_exists(self, document_id: str) -> bool:
        """Check if a document exists in the database."""
        try:
            collection = self.chroma_client.get_collection(name=document_id)
            return collection.count() > 0
        except Exception:
            return False

    def delete_document(self, document_id: str) -> bool:
        """Delete a document from the database."""
        try:
            self.chroma_client.delete_collection(name=document_id)
            return True
        except Exception:
            return False

    def list_documents(self) -> List[str]:
        """List all document IDs in the database."""
        collections = self.chroma_client.list_collections()
        return [c.name for c in collections]
