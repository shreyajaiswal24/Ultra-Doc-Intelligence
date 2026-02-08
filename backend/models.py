"""Pydantic schemas for request/response models."""

from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field


# === Request Models ===

class AskRequest(BaseModel):
    """Request model for asking a question about a document."""
    document_id: str = Field(..., description="ID of the uploaded document")
    question: str = Field(..., description="Question to ask about the document")


class ExtractRequest(BaseModel):
    """Request model for extracting structured data from a document."""
    document_id: str = Field(..., description="ID of the uploaded document")


# === Response Models ===

class UploadResponse(BaseModel):
    """Response model for document upload."""
    document_id: str
    filename: str
    chunk_count: int
    status: str = "success"
    message: Optional[str] = None


class SourceChunk(BaseModel):
    """A source chunk used to answer a question."""
    text: str
    similarity: float
    chunk_index: int


class AskResponse(BaseModel):
    """Response model for question answering."""
    answer: str
    sources: List[SourceChunk]
    confidence: float = Field(..., ge=0.0, le=1.0)
    warning: Optional[str] = None


class ShipmentData(BaseModel):
    """Structured shipment data extracted from logistics documents."""
    shipment_id: Optional[str] = None
    shipper: Optional[str] = None
    consignee: Optional[str] = None
    pickup_datetime: Optional[str] = None
    delivery_datetime: Optional[str] = None
    equipment_type: Optional[str] = None
    mode: Optional[str] = None
    rate: Optional[float] = None
    currency: Optional[str] = None
    weight: Optional[str] = None
    carrier_name: Optional[str] = None
    origin_address: Optional[str] = None
    destination_address: Optional[str] = None
    commodity: Optional[str] = None
    special_instructions: Optional[str] = None


class FieldConfidence(BaseModel):
    """Confidence score for each extracted field."""
    field_name: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    source_text: Optional[str] = None


class ExtractResponse(BaseModel):
    """Response model for structured extraction."""
    shipment_data: ShipmentData
    field_confidences: List[FieldConfidence]
    overall_confidence: float = Field(..., ge=0.0, le=1.0)
    status: str = "success"
    message: Optional[str] = None


class ErrorResponse(BaseModel):
    """Standard error response."""
    status: str = "error"
    message: str
    detail: Optional[str] = None
