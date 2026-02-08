"""Unified Streamlit app for Ultra Doc-Intelligence.

Merges backend logic directly into the Streamlit frontend so it can run
as a single process on Streamlit Community Cloud.
"""

# --- pysqlite3 monkey-patch (must be before ANY import that touches sqlite3) ---
__import__('pysqlite3')
import sys
sys.modules['sqlite3'] = sys.modules.pop('pysqlite3')

import os
import tempfile
import shutil
from pathlib import Path
from typing import Optional

import streamlit as st

# ---------------------------------------------------------------------------
# Inject API key from Streamlit secrets into env so backend modules work
# (they use os.getenv("MISTRAL_API_KEY"))
# ---------------------------------------------------------------------------
if "MISTRAL_API_KEY" in st.secrets:
    os.environ["MISTRAL_API_KEY"] = st.secrets["MISTRAL_API_KEY"]

# Backend imports (must come AFTER the monkey-patch and env injection)
from backend.document_processor import DocumentProcessor
from backend.rag_engine import RAGEngine
from backend.extractor import StructuredExtractor

# ---------------------------------------------------------------------------
# Cached initialization — runs once per app lifetime
# ---------------------------------------------------------------------------
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))
TOP_K = int(os.getenv("TOP_K_CHUNKS", "5"))
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt"}


@st.cache_resource(show_spinner="Loading models & vector store…")
def init_document_processor():
    return DocumentProcessor(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        persist_directory=CHROMA_PERSIST_DIR,
    )


@st.cache_resource(show_spinner="Loading RAG engine…")
def init_rag_engine():
    return RAGEngine(
        persist_directory=CHROMA_PERSIST_DIR,
        top_k=TOP_K,
    )


@st.cache_resource(show_spinner="Loading extractor…")
def init_extractor():
    return StructuredExtractor()


doc_processor = init_document_processor()
rag_engine = init_rag_engine()
extractor = init_extractor()

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Ultra Doc-Intelligence",
    page_icon="📄",
    layout="wide",
)

# Custom CSS
st.markdown("""
<style>
    .confidence-high { color: #28a745; font-weight: bold; }
    .confidence-medium { color: #ffc107; font-weight: bold; }
    .confidence-low { color: #dc3545; font-weight: bold; }
    .source-box {
        background-color: #f8f9fa;
        border-left: 3px solid #007bff;
        padding: 10px;
        margin: 5px 0;
        font-size: 0.9em;
    }
    .warning-box {
        background-color: #fff3cd;
        border: 1px solid #ffc107;
        padding: 10px;
        border-radius: 5px;
        margin: 10px 0;
    }
    .success-box {
        background-color: #d4edda;
        border: 1px solid #28a745;
        padding: 10px;
        border-radius: 5px;
        margin: 10px 0;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Helper functions (replace HTTP API calls with direct Python calls)
# ---------------------------------------------------------------------------

def get_confidence_class(confidence: float) -> str:
    if confidence >= 0.7:
        return "confidence-high"
    elif confidence >= 0.5:
        return "confidence-medium"
    return "confidence-low"


def get_confidence_color(confidence: float) -> str:
    if confidence >= 0.7:
        return "green"
    elif confidence >= 0.5:
        return "orange"
    return "red"


def upload_document(file) -> Optional[dict]:
    """Write UploadedFile to a temp path, then run the processing pipeline."""
    try:
        # Validate extension
        ext = Path(file.name).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            st.error(f"Unsupported file type: {ext}. Supported: {', '.join(SUPPORTED_EXTENSIONS)}")
            return None
        file_type = ext.lstrip(".")

        # Write to temp file so backend can read it
        temp_dir = tempfile.mkdtemp()
        temp_path = os.path.join(temp_dir, file.name)
        try:
            with open(temp_path, "wb") as buf:
                buf.write(file.getbuffer())

            document_id, chunk_count, _ = doc_processor.process_document(
                file_path=temp_path,
                filename=file.name,
                file_type=file_type,
            )
            return {
                "document_id": document_id,
                "filename": file.name,
                "chunk_count": chunk_count,
                "status": "success",
            }
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    except Exception as e:
        st.error(f"Upload failed: {e}")
        return None


def ask_question(document_id: str, question: str) -> Optional[dict]:
    """Ask a question — calls RAGEngine.ask() directly."""
    try:
        if not doc_processor.document_exists(document_id):
            st.error(f"Document not found: {document_id}")
            return None
        if not question.strip():
            st.error("Question cannot be empty")
            return None

        response = rag_engine.ask(document_id=document_id, question=question)
        # Convert Pydantic model → dict so the UI code works identically
        return response.model_dump()
    except Exception as e:
        st.error(f"Question failed: {e}")
        return None


def extract_data(document_id: str) -> Optional[dict]:
    """Extract structured data — calls Extractor directly."""
    try:
        if not doc_processor.document_exists(document_id):
            st.error(f"Document not found: {document_id}")
            return None

        full_text = doc_processor.get_full_text(document_id)
        response = extractor.extract(full_text)
        return response.model_dump()
    except Exception as e:
        st.error(f"Extraction failed: {e}")
        return None


def get_documents() -> list:
    """List all indexed documents."""
    try:
        return doc_processor.list_documents()
    except Exception:
        return []


def delete_document(document_id: str) -> bool:
    """Delete a document from the vector store."""
    try:
        return doc_processor.delete_document(document_id)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Main UI (identical to the original frontend/app.py)
# ---------------------------------------------------------------------------
st.title("📄 Ultra Doc-Intelligence")
st.markdown("*AI-powered logistics document Q&A with RAG and structured extraction*")

# Sidebar — document management
with st.sidebar:
    st.header("📁 Document Management")

    uploaded_file = st.file_uploader(
        "Upload Document",
        type=["pdf", "docx", "txt"],
        help="Supported formats: PDF, DOCX, TXT",
    )

    if uploaded_file:
        if st.button("📤 Process Document", type="primary"):
            with st.spinner("Processing document..."):
                result = upload_document(uploaded_file)
                if result:
                    st.session_state["current_document"] = result["document_id"]
                    st.session_state["document_info"] = result
                    st.success(f"✅ Uploaded: {result['chunk_count']} chunks created")

    st.divider()

    st.subheader("📋 Available Documents")
    documents = get_documents()

    if documents:
        selected_doc = st.selectbox(
            "Select Document",
            options=documents,
            index=0 if "current_document" not in st.session_state else (
                documents.index(st.session_state["current_document"])
                if st.session_state.get("current_document") in documents else 0
            ),
        )

        if selected_doc:
            st.session_state["current_document"] = selected_doc

        if st.button("🗑️ Delete Selected", type="secondary"):
            if delete_document(selected_doc):
                st.success("Document deleted")
                if "current_document" in st.session_state:
                    del st.session_state["current_document"]
                st.rerun()
            else:
                st.error("Failed to delete document")
    else:
        st.info("No documents uploaded yet")

    st.divider()

    if st.button("🔄 Clear Session"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

# Guard: require a document to be selected
if "current_document" not in st.session_state:
    st.info("👆 Upload a document using the sidebar to get started")
    st.stop()

current_doc = st.session_state["current_document"]
st.success(f"📄 Active Document: `{current_doc}`")

# Tabs
tab1, tab2 = st.tabs(["💬 Q&A", "📊 Extract Data"])

# --- Tab 1: Question & Answer ---
with tab1:
    st.header("Ask Questions About Your Document")

    question = st.text_input(
        "Enter your question",
        placeholder="e.g., What is the carrier rate? Who is the shipper?",
        key="question_input",
    )

    col1, col2 = st.columns([1, 4])
    with col1:
        ask_button = st.button("🔍 Ask", type="primary", disabled=not question)

    if ask_button and question:
        with st.spinner("Searching document and generating answer..."):
            result = ask_question(current_doc, question)

        if result:
            st.subheader("Answer")

            if result.get("warning"):
                st.markdown(
                    f'<div class="warning-box">⚠️ {result["warning"]}</div>',
                    unsafe_allow_html=True,
                )

            st.write(result["answer"])

            confidence = result["confidence"]
            conf_color = get_confidence_color(confidence)
            st.markdown(f"**Confidence:** :{conf_color}[{confidence:.0%}]")
            st.progress(confidence)

            if result.get("sources"):
                st.subheader("📚 Sources")
                for i, source in enumerate(result["sources"], 1):
                    with st.expander(f"Source {i} (Similarity: {source['similarity']:.2%})"):
                        st.markdown(
                            f'<div class="source-box">{source["text"]}</div>',
                            unsafe_allow_html=True,
                        )

    with st.expander("💡 Example Questions"):
        st.markdown("""
        - What is the shipment ID?
        - Who is the carrier?
        - What is the total rate?
        - When is the pickup date?
        - What is the destination address?
        - What type of equipment is required?
        - Are there any special instructions?
        """)

# --- Tab 2: Structured Extraction ---
with tab2:
    st.header("Extract Structured Shipment Data")

    st.markdown("""
    Click the button below to automatically extract structured logistics data
    from your document, including shipment IDs, addresses, rates, and more.
    """)

    if st.button("📊 Extract Shipment Data", type="primary"):
        with st.spinner("Extracting structured data..."):
            result = extract_data(current_doc)

        if result:
            if result["status"] == "error":
                st.error(f"Extraction failed: {result.get('message', 'Unknown error')}")
            else:
                overall_conf = result["overall_confidence"]
                conf_color = get_confidence_color(overall_conf)
                st.markdown(f"**Overall Extraction Confidence:** :{conf_color}[{overall_conf:.0%}]")
                st.progress(overall_conf)

                if result.get("message"):
                    st.info(result["message"])

                st.subheader("📋 Extracted Fields")

                shipment_data = result["shipment_data"]
                field_confidences = {fc["field_name"]: fc for fc in result["field_confidences"]}

                col1, col2 = st.columns(2)

                fields_col1 = [
                    ("shipment_id", "Shipment ID"),
                    ("shipper", "Shipper"),
                    ("consignee", "Consignee"),
                    ("carrier_name", "Carrier"),
                    ("mode", "Mode"),
                    ("equipment_type", "Equipment"),
                    ("commodity", "Commodity"),
                ]

                fields_col2 = [
                    ("pickup_datetime", "Pickup Date/Time"),
                    ("delivery_datetime", "Delivery Date/Time"),
                    ("origin_address", "Origin Address"),
                    ("destination_address", "Destination Address"),
                    ("rate", "Rate"),
                    ("currency", "Currency"),
                    ("weight", "Weight"),
                ]

                with col1:
                    for field_key, field_label in fields_col1:
                        value = shipment_data.get(field_key)
                        if value is not None:
                            fc = field_confidences.get(field_key, {})
                            conf = fc.get("confidence", 0)
                            conf_color = get_confidence_color(conf)
                            st.markdown(f"**{field_label}:** {value} :{conf_color}[({conf:.0%})]")
                        else:
                            st.markdown(f"**{field_label}:** *Not found*")

                with col2:
                    for field_key, field_label in fields_col2:
                        value = shipment_data.get(field_key)
                        if value is not None:
                            fc = field_confidences.get(field_key, {})
                            conf = fc.get("confidence", 0)
                            conf_color = get_confidence_color(conf)
                            st.markdown(f"**{field_label}:** {value} :{conf_color}[({conf:.0%})]")
                        else:
                            st.markdown(f"**{field_label}:** *Not found*")

                if shipment_data.get("special_instructions"):
                    st.markdown("---")
                    st.markdown(f"**Special Instructions:** {shipment_data['special_instructions']}")

                with st.expander("🔧 View Raw JSON"):
                    st.json(shipment_data)

# Footer
st.divider()
st.markdown(
    "<small>Ultra Doc-Intelligence v1.0 | Powered by Mistral AI & ChromaDB</small>",
    unsafe_allow_html=True,
)
