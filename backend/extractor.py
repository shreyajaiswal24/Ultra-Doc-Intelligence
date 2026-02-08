"""Structured data extraction from logistics documents."""

import os
import json
from typing import Optional

from .gemini_client import generate_content
from .models import ShipmentData, FieldConfidence, ExtractResponse
from .guardrails import ExtractionGuardrails


class StructuredExtractor:
    """Extract structured shipment data from logistics documents."""

    EXTRACTION_PROMPT = """You are a logistics document parser. Extract the following fields from the document.
Return a JSON object with these exact field names. Use null for any field not found in the document.

FIELDS TO EXTRACT:
- shipment_id: Shipment/BOL/PRO number or tracking ID
- shipper: Name of the shipping company or sender
- consignee: Name of the receiving party
- pickup_datetime: Pickup date and time (preserve original format)
- delivery_datetime: Delivery date and time (preserve original format)
- equipment_type: Type of equipment (e.g., "53' Dry Van", "Flatbed", "Reefer")
- mode: Transportation mode (e.g., "FTL", "LTL", "Rail", "Air")
- rate: Numerical rate/price (numbers only, no currency symbol)
- currency: Currency code (e.g., "USD", "CAD", "EUR")
- weight: Weight with unit (e.g., "45,000 lbs", "20,000 kg")
- carrier_name: Name of the carrier/trucking company
- origin_address: Full pickup/origin address
- destination_address: Full delivery/destination address
- commodity: Description of goods being shipped
- special_instructions: Any special handling or delivery instructions

DOCUMENT:
{document_text}

IMPORTANT:
- Extract exactly what is in the document - do not infer or guess
- Use null for fields that are not present
- For rate, extract only the number (e.g., 2500.00 not "$2,500.00")
- Preserve date/time formats as they appear in the document

Respond with ONLY a valid JSON object, no other text or markdown formatting:"""

    def __init__(self):
        if not os.getenv("MISTRAL_API_KEY"):
            raise ValueError("MISTRAL_API_KEY not set in environment")
        self.guardrails = ExtractionGuardrails()

    def extract(self, document_text: str) -> ExtractResponse:
        """
        Extract structured shipment data from document text.
        """
        if not document_text or not document_text.strip():
            return ExtractResponse(
                shipment_data=ShipmentData(),
                field_confidences=[],
                overall_confidence=0.0,
                status="error",
                message="Document is empty"
            )

        # Truncate very long documents (keep first ~15k chars for context window)
        max_chars = 15000
        truncated = False
        if len(document_text) > max_chars:
            document_text = document_text[:max_chars]
            truncated = True

        prompt = self.EXTRACTION_PROMPT.format(document_text=document_text)

        try:
            response_text = generate_content(prompt).strip()

            # Parse JSON response
            try:
                # Clean up response if needed
                if response_text.startswith("```"):
                    response_text = response_text.split("```")[1]
                    if response_text.startswith("json"):
                        response_text = response_text[4:]
                    response_text = response_text.strip()

                extracted_raw = json.loads(response_text)
            except json.JSONDecodeError as e:
                return ExtractResponse(
                    shipment_data=ShipmentData(),
                    field_confidences=[],
                    overall_confidence=0.0,
                    status="error",
                    message=f"Failed to parse extraction response: {str(e)}"
                )

            # Validate and create ShipmentData
            shipment_data = ShipmentData(
                shipment_id=extracted_raw.get("shipment_id"),
                shipper=extracted_raw.get("shipper"),
                consignee=extracted_raw.get("consignee"),
                pickup_datetime=extracted_raw.get("pickup_datetime"),
                delivery_datetime=extracted_raw.get("delivery_datetime"),
                equipment_type=extracted_raw.get("equipment_type"),
                mode=extracted_raw.get("mode"),
                rate=self._parse_rate(extracted_raw.get("rate")),
                currency=extracted_raw.get("currency"),
                weight=extracted_raw.get("weight"),
                carrier_name=extracted_raw.get("carrier_name"),
                origin_address=extracted_raw.get("origin_address"),
                destination_address=extracted_raw.get("destination_address"),
                commodity=extracted_raw.get("commodity"),
                special_instructions=extracted_raw.get("special_instructions")
            )

            # Calculate field confidences
            _, field_confidences_raw, overall_confidence = self.guardrails.validate_extraction(
                extracted_raw,
                document_text
            )

            field_confidences = [
                FieldConfidence(
                    field_name=fc["field_name"],
                    confidence=fc["confidence"],
                    source_text=fc["source_text"]
                )
                for fc in field_confidences_raw
            ]

            message = None
            if truncated:
                message = "Document was truncated due to length. Some information may be missing."

            return ExtractResponse(
                shipment_data=shipment_data,
                field_confidences=field_confidences,
                overall_confidence=overall_confidence,
                status="success",
                message=message
            )

        except Exception as e:
            return ExtractResponse(
                shipment_data=ShipmentData(),
                field_confidences=[],
                overall_confidence=0.0,
                status="error",
                message=f"Extraction failed: {str(e)}"
            )

    def _parse_rate(self, rate_value) -> Optional[float]:
        """Parse rate value to float, handling various formats."""
        if rate_value is None:
            return None

        if isinstance(rate_value, (int, float)):
            return float(rate_value)

        if isinstance(rate_value, str):
            # Remove currency symbols and commas
            cleaned = rate_value.replace("$", "").replace(",", "").replace(" ", "")
            try:
                return float(cleaned)
            except ValueError:
                return None

        return None
