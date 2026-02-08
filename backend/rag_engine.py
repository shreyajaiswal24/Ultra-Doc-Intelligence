"""RAG engine for retrieval and answer generation."""

import os
import json
from typing import Optional, List, Tuple

from sentence_transformers import SentenceTransformer
import chromadb

from .gemini_client import generate_content
from .guardrails import Guardrails
from .models import SourceChunk, AskResponse


class RAGEngine:
    """Retrieval-Augmented Generation engine."""

    def __init__(
        self,
        persist_directory: str = "./chroma_db",
        top_k: int = 5
    ):
        self.persist_directory = persist_directory
        self.top_k = top_k

        # Initialize components
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        self.chroma_client = chromadb.PersistentClient(path=persist_directory)
        self.guardrails = Guardrails()

        # Validate Mistral API key is set
        if not os.getenv("MISTRAL_API_KEY"):
            raise ValueError("MISTRAL_API_KEY not set in environment")

    def retrieve_chunks(
        self,
        document_id: str,
        query: str,
        top_k: Optional[int] = None
    ) -> Tuple[List[str], List[float], List[int]]:
        """
        Retrieve relevant chunks for a query.

        Returns: (chunks, similarities, chunk_indices)
        """
        top_k = top_k or self.top_k

        try:
            collection = self.chroma_client.get_collection(name=document_id)
        except Exception:
            raise ValueError(f"Document not found: {document_id}")

        # Generate query embedding
        query_embedding = self.embedding_model.encode([query])[0].tolist()

        # Query ChromaDB
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "distances", "metadatas"]
        )

        if not results["documents"] or not results["documents"][0]:
            return [], [], []

        chunks = results["documents"][0]
        # ChromaDB returns distances; convert to similarities (1 - distance for cosine)
        distances = results["distances"][0]
        similarities = [1 - d for d in distances]
        chunk_indices = [m["chunk_index"] for m in results["metadatas"][0]]

        return chunks, similarities, chunk_indices

    def generate_answer(
        self,
        question: str,
        chunks: List[str],
        similarities: List[float]
    ) -> Tuple[str, List[str]]:
        """
        Generate answer using Gemini based on retrieved chunks.

        Returns: (answer, source_quotes)
        """
        # Format context from chunks
        context = "\n\n---\n\n".join([
            f"[Chunk {i+1}, Relevance: {sim:.2f}]\n{chunk}"
            for i, (chunk, sim) in enumerate(zip(chunks, similarities))
        ])

        prompt = f"""You are a helpful assistant answering questions about documents.
Answer ONLY based on the provided context. If the answer is not in the context, say "Not found in document."

CONTEXT:
{context}

QUESTION: {question}

Provide your response in the following JSON format:
{{
    "answer": "Your answer based strictly on the context",
    "source_quotes": ["Exact quote 1 from context", "Exact quote 2 from context"]
}}

Important:
- Only use information from the context above
- Include 1-3 exact quotes from the context that support your answer
- If you cannot find the answer, respond with {{"answer": "Not found in document.", "source_quotes": []}}
- Be concise but complete
- Return ONLY valid JSON, no other text"""

        try:
            response_text = generate_content(prompt).strip()

            # Parse JSON response
            try:
                # Try to extract JSON from response
                json_match = response_text
                if "```json" in response_text:
                    json_match = response_text.split("```json")[1].split("```")[0]
                elif "```" in response_text:
                    json_match = response_text.split("```")[1].split("```")[0]

                parsed = json.loads(json_match)
                answer = parsed.get("answer", response_text)
                source_quotes = parsed.get("source_quotes", [])
            except json.JSONDecodeError:
                # Fallback: use raw response
                answer = response_text
                source_quotes = []

            return answer, source_quotes

        except Exception as e:
            raise RuntimeError(f"Failed to generate answer: {str(e)}")

    def ask(self, document_id: str, question: str) -> AskResponse:
        """
        Full RAG pipeline: retrieve → generate → validate.
        """
        # Retrieve relevant chunks
        chunks, similarities, chunk_indices = self.retrieve_chunks(document_id, question)

        if not chunks:
            return AskResponse(
                answer="No content found in document.",
                sources=[],
                confidence=0.0,
                warning="Document appears to be empty or not indexed properly."
            )

        # Check if we should even attempt an answer
        max_sim = max(similarities) if similarities else 0.0
        if self.guardrails.should_refuse(max_sim):
            return AskResponse(
                answer="Not found in document. The question doesn't appear to be related to the document content.",
                sources=[
                    SourceChunk(text=chunk[:200] + "...", similarity=sim, chunk_index=idx)
                    for chunk, sim, idx in zip(chunks[:2], similarities[:2], chunk_indices[:2])
                ],
                confidence=0.0,
                warning=None
            )

        # Generate answer
        answer, source_quotes = self.generate_answer(question, chunks, similarities)

        # Validate and get confidence
        final_answer, confidence, warning = self.guardrails.validate_answer(
            answer=answer,
            chunks=chunks,
            similarities=similarities,
            source_quotes=source_quotes
        )

        # Build source chunks for response
        sources = [
            SourceChunk(
                text=chunk[:500] + ("..." if len(chunk) > 500 else ""),
                similarity=round(sim, 3),
                chunk_index=idx
            )
            for chunk, sim, idx in zip(chunks, similarities, chunk_indices)
        ]

        return AskResponse(
            answer=final_answer,
            sources=sources,
            confidence=confidence,
            warning=warning
        )
