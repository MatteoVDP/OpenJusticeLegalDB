import hashlib
import re
from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import AnalyzerResult

analyzer = AnalyzerEngine()
anonymizer = AnonymizerEngine()


def compute_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunk_text_issue_based(text: str, max_chunk_size: int = 1200):
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    chunks = []
    current = []
    current_len = 0

    for paragraph in paragraphs:
        if current_len + len(paragraph) > max_chunk_size and current:
            chunks.append("\n\n".join(current))
            current = [paragraph]
            current_len = len(paragraph)
        else:
            current.append(paragraph)
            current_len += len(paragraph)

    if current:
        chunks.append("\n\n".join(current))

    return chunks


def resolve_coreferences(text: str, legal_entities: list[str]) -> str:
    normalized = text
    for entity in legal_entities:
        pattern = re.compile(rf"\b(the|this|that|these|those|it|they)\b", flags=re.IGNORECASE)
        normalized = pattern.sub(entity, normalized, count=1)
    return normalized


def scrub_pii(text: str) -> str:
    if not text:
        return text
    results = analyzer.analyze(text=text, language="en", all_fields=True)
    if not results:
        return text
    return anonymizer.anonymize(text=text, analyzer_results=results).text


def split_by_sentence(text: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return [sentence.strip() for sentence in sentences if sentence.strip()]


def extract_affected_sentences(text: str, fragments: list[str]) -> list[str]:
    sentences = split_by_sentence(text)
    affected = [sentence for sentence in sentences if any(fragment.lower() in sentence.lower() for fragment in fragments)]
    return affected
