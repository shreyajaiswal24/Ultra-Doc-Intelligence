"""Confidence scoring and validation guardrails."""

from typing import Optional, List, Tuple
import re


class Guardrails:
    """Handles confidence scoring and answer validation."""

    # Thresholds
    MIN_SIMILARITY_THRESHOLD = 0.3  # Minimum similarity to consider relevant
    LOW_CONFIDENCE_THRESHOLD = 0.5  # Below this, add warning
    REFUSE_THRESHOLD = 0.3  # Below this, refuse to answer

    def __init__(self):
        pass

    def calculate_retrieval_similarity(self, similarities: List[float]) -> float:
        """
        Calculate retrieval quality score based on chunk similarities.
        Uses weighted average favoring top results.
        """
        if not similarities:
            return 0.0

        # Weight top results more heavily
        weights = [1.0 / (i + 1) for i in range(len(similarities))]
        weighted_sum = sum(s * w for s, w in zip(similarities, weights))
        total_weight = sum(weights)

        return weighted_sum / total_weight

    def calculate_chunk_agreement(
        self,
        answer: str,
        chunks: List[str],
        similarities: List[float]
    ) -> float:
        """
        Measure how many chunks support the answer.
        Higher score if multiple relevant chunks contain answer-related content.
        Also rewards strong single-chunk matches (factual answers like addresses/names).
        """
        if not chunks or not answer:
            return 0.0

        # Extract key terms from answer (simple approach: words > 3 chars)
        answer_terms = set(
            word.lower() for word in re.findall(r'\b\w+\b', answer)
            if len(word) > 3
        )

        if not answer_terms:
            return 0.5  # Neutral if no meaningful terms

        # Count chunks that contain answer terms and track best match
        supporting_chunks = 0
        best_term_ratio = 0.0
        for chunk, sim in zip(chunks, similarities):
            if sim < self.MIN_SIMILARITY_THRESHOLD:
                continue

            chunk_lower = chunk.lower()
            matching_terms = sum(1 for term in answer_terms if term in chunk_lower)
            term_ratio = matching_terms / len(answer_terms)
            best_term_ratio = max(best_term_ratio, term_ratio)

            if term_ratio > 0.3:  # At least 30% of answer terms in chunk
                supporting_chunks += 1

        if len(chunks) == 0:
            return 0.0

        # Multi-chunk agreement score
        agreement_ratio = supporting_chunks / min(len(chunks), 5)

        # If at least one chunk strongly supports the answer (>60% terms match),
        # give a minimum floor score. Factual answers (addresses, names, rates)
        # often appear in only one chunk but are still correct.
        if best_term_ratio >= 0.6 and supporting_chunks >= 1:
            return max(0.6, min(1.0, agreement_ratio))

        return min(1.0, agreement_ratio)

    def calculate_groundedness(
        self,
        answer: str,
        source_quotes: List[str],
        chunks: List[str]
    ) -> float:
        """
        Measure how well the answer is grounded in source text.
        Uses both phrase matching and individual word matching for robustness.
        """
        if not answer:
            return 0.0

        # Combine all source material and normalize (strip punctuation for matching)
        all_sources = " ".join(source_quotes + chunks).lower()
        all_sources_clean = re.sub(r'[^\w\s]', ' ', all_sources)

        if not all_sources.strip():
            return 0.0

        # Clean answer for matching (remove punctuation that breaks phrase matching)
        answer_clean = re.sub(r'[^\w\s]', ' ', answer.lower())
        answer_words = answer_clean.split()

        # Score 1: Phrase matching (2-3 word sequences) on cleaned text
        phrases_found = 0
        total_phrases = 0
        for i in range(len(answer_words)):
            for length in [2, 3]:
                if i + length <= len(answer_words):
                    phrase = " ".join(answer_words[i:i + length])
                    if self._is_common_phrase(phrase):
                        continue
                    total_phrases += 1
                    if phrase in all_sources_clean:
                        phrases_found += 1

        phrase_score = (phrases_found / total_phrases) if total_phrases > 0 else 0.5

        # Score 2: Individual significant word matching
        significant_words = [w for w in answer_words if len(w) > 3]
        if significant_words:
            words_found = sum(1 for w in significant_words if w in all_sources_clean)
            word_score = words_found / len(significant_words)
        else:
            word_score = 0.5

        # Combine: weight word matching higher since it's more robust
        # for factual answers (addresses, names, numbers)
        return 0.4 * phrase_score + 0.6 * word_score

    def _is_common_phrase(self, phrase: str) -> bool:
        """Check if a phrase is too common to be meaningful."""
        common_phrases = {
            "the", "is", "are", "was", "were", "be", "been", "being",
            "have", "has", "had", "do", "does", "did", "will", "would",
            "could", "should", "may", "might", "must", "shall",
            "this is", "that is", "it is", "there is", "there are",
            "based on", "according to", "in the", "of the", "to the",
            "and the", "for the", "with the", "from the", "by the"
        }
        return phrase in common_phrases or len(phrase) < 5

    def calculate_confidence(
        self,
        answer: str,
        chunks: List[str],
        similarities: List[float],
        source_quotes: Optional[List[str]] = None
    ) -> float:
        """
        Calculate overall confidence score (0-1).

        Formula:
        confidence = (
            0.4 * retrieval_similarity +
            0.3 * chunk_agreement +
            0.3 * answer_groundedness
        )
        """
        source_quotes = source_quotes or []

        # Component scores
        retrieval_score = self.calculate_retrieval_similarity(similarities)
        agreement_score = self.calculate_chunk_agreement(answer, chunks, similarities)
        groundedness_score = self.calculate_groundedness(answer, source_quotes, chunks)

        # Weighted combination
        confidence = (
            0.4 * retrieval_score +
            0.3 * agreement_score +
            0.3 * groundedness_score
        )

        return round(confidence, 3)

    def should_refuse(self, max_similarity: float) -> bool:
        """Check if we should refuse to answer due to low relevance."""
        return max_similarity < self.MIN_SIMILARITY_THRESHOLD

    def get_warning(self, confidence: float) -> Optional[str]:
        """Get warning message if confidence is low."""
        if confidence < self.REFUSE_THRESHOLD:
            return "Very low confidence - unable to provide a reliable answer."
        elif confidence < self.LOW_CONFIDENCE_THRESHOLD:
            return "Low confidence - please verify this answer manually."
        return None

    def validate_answer(
        self,
        answer: str,
        chunks: List[str],
        similarities: List[float],
        source_quotes: Optional[List[str]] = None
    ) -> Tuple[str, float, Optional[str]]:
        """
        Validate answer and apply guardrails.

        Returns: (final_answer, confidence, warning)
        """
        # Check if top similarity is too low
        max_sim = max(similarities) if similarities else 0.0

        if self.should_refuse(max_sim):
            return (
                "Not found in document. The question doesn't appear to be related to the document content.",
                0.0,
                None
            )

        # Calculate confidence
        confidence = self.calculate_confidence(
            answer, chunks, similarities, source_quotes
        )

        # Get warning if needed
        warning = self.get_warning(confidence)

        # If extremely low confidence, modify answer
        if confidence < self.REFUSE_THRESHOLD:
            return (
                f"Unable to provide a reliable answer. The information may not be in the document. "
                f"Original attempt: {answer}",
                confidence,
                warning
            )

        return answer, confidence, warning


class ExtractionGuardrails:
    """Guardrails specific to structured data extraction."""

    def calculate_field_confidence(
        self,
        field_name: str,
        field_value: Optional[str],
        source_text: str
    ) -> float:
        """Calculate confidence for a single extracted field."""
        if field_value is None:
            return 0.0

        field_value_lower = str(field_value).lower()
        source_lower = source_text.lower()

        # Check if exact value exists in source
        if field_value_lower in source_lower:
            return 0.95

        # Check for partial matches (for dates, numbers, etc.)
        value_parts = field_value_lower.split()
        parts_found = sum(1 for part in value_parts if part in source_lower)

        if value_parts:
            partial_score = parts_found / len(value_parts)
            return 0.5 + (0.4 * partial_score)

        return 0.3  # Low confidence if no match found

    def validate_extraction(
        self,
        extracted_data: dict,
        source_text: str
    ) -> Tuple[dict, list, float]:
        """
        Validate extracted data against source text.

        Returns: (validated_data, field_confidences, overall_confidence)
        """
        field_confidences = []
        confidence_scores = []

        for field_name, field_value in extracted_data.items():
            if field_value is not None:
                conf = self.calculate_field_confidence(field_name, field_value, source_text)
                field_confidences.append({
                    "field_name": field_name,
                    "confidence": conf,
                    "source_text": self._find_source_snippet(str(field_value), source_text)
                })
                confidence_scores.append(conf)

        overall_confidence = (
            sum(confidence_scores) / len(confidence_scores)
            if confidence_scores else 0.0
        )

        return extracted_data, field_confidences, round(overall_confidence, 3)

    def _find_source_snippet(
        self,
        value: str,
        source_text: str,
        context_chars: int = 50
    ) -> Optional[str]:
        """Find the source text snippet containing the extracted value."""
        value_lower = value.lower()
        source_lower = source_text.lower()

        pos = source_lower.find(value_lower)
        if pos == -1:
            # Try finding partial match
            value_parts = value_lower.split()
            for part in value_parts:
                if len(part) > 3:
                    pos = source_lower.find(part)
                    if pos != -1:
                        break

        if pos == -1:
            return None

        start = max(0, pos - context_chars)
        end = min(len(source_text), pos + len(value) + context_chars)

        snippet = source_text[start:end]
        if start > 0:
            snippet = "..." + snippet
        if end < len(source_text):
            snippet = snippet + "..."

        return snippet
