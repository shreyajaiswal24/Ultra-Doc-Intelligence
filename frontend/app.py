"""Streamlit UI for Ultra Doc-Intelligence."""

import streamlit as st
import requests
import json
from typing import Optional

# Configuration
API_BASE_URL = "http://localhost:8000"

# Page config
st.set_page_config(
    page_title="Ultra Doc-Intelligence",
    page_icon="📄",
    layout="wide"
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


def check_api_health() -> bool:
    """Check if the API is running."""
    try:
        response = requests.get(f"{API_BASE_URL}/", timeout=5)
        return response.status_code == 200
    except Exception:
        return False


def get_confidence_class(confidence: float) -> str:
    """Get CSS class based on confidence level."""
    if confidence >= 0.7:
        return "confidence-high"
    elif confidence >= 0.5:
        return "confidence-medium"
    else:
        return "confidence-low"


def get_confidence_color(confidence: float) -> str:
    """Get color based on confidence level."""
    if confidence >= 0.7:
        return "green"
    elif confidence >= 0.5:
        return "orange"
    else:
        return "red"


def upload_document(file) -> Optional[dict]:
    """Upload a document to the API."""
    try:
        files = {"file": (file.name, file, file.type)}
        response = requests.post(f"{API_BASE_URL}/upload", files=files)

        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Upload failed: {response.json().get('detail', 'Unknown error')}")
            return None
    except Exception as e:
        st.error(f"Upload failed: {str(e)}")
        return None


def ask_question(document_id: str, question: str) -> Optional[dict]:
    """Ask a question about a document."""
    try:
        response = requests.post(
            f"{API_BASE_URL}/ask",
            json={"document_id": document_id, "question": question}
        )

        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Question failed: {response.json().get('detail', 'Unknown error')}")
            return None
    except Exception as e:
        st.error(f"Question failed: {str(e)}")
        return None


def extract_data(document_id: str) -> Optional[dict]:
    """Extract structured data from a document."""
    try:
        response = requests.post(
            f"{API_BASE_URL}/extract",
            json={"document_id": document_id}
        )

        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Extraction failed: {response.json().get('detail', 'Unknown error')}")
            return None
    except Exception as e:
        st.error(f"Extraction failed: {str(e)}")
        return None


def get_documents() -> list:
    """Get list of uploaded documents."""
    try:
        response = requests.get(f"{API_BASE_URL}/documents")
        if response.status_code == 200:
            return response.json().get("documents", [])
        return []
    except Exception:
        return []


def delete_document(document_id: str) -> bool:
    """Delete a document."""
    try:
        response = requests.delete(f"{API_BASE_URL}/documents/{document_id}")
        return response.status_code == 200
    except Exception:
        return False


# Main UI
st.title("📄 Ultra Doc-Intelligence")
st.markdown("*AI-powered logistics document Q&A with RAG and structured extraction*")

# Check API health
if not check_api_health():
    st.error("⚠️ Backend API is not running. Please start the API server first:")
    st.code("cd ultra-doc-intelligence && uvicorn backend.main:app --reload", language="bash")
    st.stop()

# Sidebar for document management
with st.sidebar:
    st.header("📁 Document Management")

    # File uploader
    uploaded_file = st.file_uploader(
        "Upload Document",
        type=["pdf", "docx", "txt"],
        help="Supported formats: PDF, DOCX, TXT"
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

    # Document selector
    st.subheader("📋 Available Documents")
    documents = get_documents()

    if documents:
        selected_doc = st.selectbox(
            "Select Document",
            options=documents,
            index=0 if "current_document" not in st.session_state else (
                documents.index(st.session_state["current_document"])
                if st.session_state.get("current_document") in documents else 0
            )
        )

        if selected_doc:
            st.session_state["current_document"] = selected_doc

        # Delete button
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

    # Clear session
    if st.button("🔄 Clear Session"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

# Main content area
if "current_document" not in st.session_state:
    st.info("👆 Upload a document using the sidebar to get started")
    st.stop()

current_doc = st.session_state["current_document"]
st.success(f"📄 Active Document: `{current_doc}`")

# Create tabs for different functions
tab1, tab2 = st.tabs(["💬 Q&A", "📊 Extract Data"])

# Tab 1: Question & Answer
with tab1:
    st.header("Ask Questions About Your Document")

    # Question input
    question = st.text_input(
        "Enter your question",
        placeholder="e.g., What is the carrier rate? Who is the shipper?",
        key="question_input"
    )

    col1, col2 = st.columns([1, 4])
    with col1:
        ask_button = st.button("🔍 Ask", type="primary", disabled=not question)

    if ask_button and question:
        with st.spinner("Searching document and generating answer..."):
            result = ask_question(current_doc, question)

        if result:
            # Display answer
            st.subheader("Answer")

            # Warning if present
            if result.get("warning"):
                st.markdown(
                    f'<div class="warning-box">⚠️ {result["warning"]}</div>',
                    unsafe_allow_html=True
                )

            st.write(result["answer"])

            # Confidence meter
            confidence = result["confidence"]
            conf_color = get_confidence_color(confidence)
            st.markdown(f"**Confidence:** :{conf_color}[{confidence:.0%}]")
            st.progress(confidence)

            # Sources
            if result.get("sources"):
                st.subheader("📚 Sources")
                for i, source in enumerate(result["sources"], 1):
                    with st.expander(f"Source {i} (Similarity: {source['similarity']:.2%})"):
                        st.markdown(
                            f'<div class="source-box">{source["text"]}</div>',
                            unsafe_allow_html=True
                        )

    # Example questions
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

# Tab 2: Structured Extraction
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
                # Overall confidence
                overall_conf = result["overall_confidence"]
                conf_color = get_confidence_color(overall_conf)
                st.markdown(f"**Overall Extraction Confidence:** :{conf_color}[{overall_conf:.0%}]")
                st.progress(overall_conf)

                if result.get("message"):
                    st.info(result["message"])

                # Display extracted data
                st.subheader("📋 Extracted Fields")

                shipment_data = result["shipment_data"]
                field_confidences = {fc["field_name"]: fc for fc in result["field_confidences"]}

                # Create two columns for display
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

                # Special instructions (full width)
                if shipment_data.get("special_instructions"):
                    st.markdown("---")
                    st.markdown(f"**Special Instructions:** {shipment_data['special_instructions']}")

                # Raw JSON view
                with st.expander("🔧 View Raw JSON"):
                    st.json(shipment_data)

# Footer
st.divider()
st.markdown(
    "<small>Ultra Doc-Intelligence v1.0 | Powered by Google Gemini & ChromaDB</small>",
    unsafe_allow_html=True
)
