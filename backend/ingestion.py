import datetime
import json
from typing import Any

import pinecone
from neo4j import GraphDatabase
from sqlalchemy import select

from langchain_openai import OpenAIEmbeddings

from .config import settings
from .database import SessionLocal, engine
from .models import Base, Citation, LegalNode
from .utils import compute_sha256, chunk_text_issue_based, resolve_coreferences, scrub_pii

IN_MEMORY_INDEX: dict[str, tuple[list[float], dict[str, Any]]] = {}


class InMemoryVectorIndex:
    def upsert(self, items: list[tuple[str, list[float], dict[str, Any]]]):
        for vector_id, vector, metadata in items:
            IN_MEMORY_INDEX[vector_id] = (vector, metadata)

    def query(self, vector: list[float], top_k: int = 4, include_metadata: bool = True, include_values: bool = False):
        scores = []
        for vector_id, (existing_vector, metadata) in IN_MEMORY_INDEX.items():
            similarity = sum(a * b for a, b in zip(vector, existing_vector))
            scores.append({"id": vector_id, "score": similarity, "metadata": metadata})
        scores.sort(key=lambda match: match["score"], reverse=True)
        return {"matches": scores[:top_k]}


def initialize_storage() -> None:
    Base.metadata.create_all(bind=engine)
    if settings.PINECONE_API_KEY:
        pinecone.init(api_key=settings.PINECONE_API_KEY, environment=settings.PINECONE_ENV)
        if settings.PINECONE_INDEX_NAME not in pinecone.list_indexes():
            pinecone.create_index(settings.PINECONE_INDEX_NAME, dimension=1536)


def get_embedding(text: str) -> list[float]:
    if settings.OPENAI_API_KEY:
        embedder = OpenAIEmbeddings(openai_api_key=settings.OPENAI_API_KEY)
        return embedder.embed_query(text)
    digest = compute_sha256(text)
    vector = [float(int(digest[i : i + 8], 16) % 1000) / 1000.0 for i in range(0, 128, 8)]
    return vector


def get_pinecone_index():
    if not settings.PINECONE_API_KEY:
        return InMemoryVectorIndex()
    pinecone.init(api_key=settings.PINECONE_API_KEY, environment=settings.PINECONE_ENV)
    return pinecone.Index(settings.PINECONE_INDEX_NAME)


def get_neo4j_driver():
    try:
        return GraphDatabase.driver(settings.NEO4J_URI, auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD))
    except Exception:
        return None


def upsert_node(node: LegalNode) -> LegalNode:
    with SessionLocal() as session:
        session.add(node)
        session.commit()
        session.refresh(node)
    return node


def index_to_pinecone(node: LegalNode) -> None:
    index = get_pinecone_index()
    embedding = get_embedding(node.text)
    metadata = {
        "node_id": node.node_id,
        "node_type": node.node_type,
        "title": node.title,
        "is_good_law": node.is_good_law,
    }
    index.upsert([(node.node_id, embedding, metadata)])


def create_neo4j_edge(from_node_id: str, to_node_id: str, relation: str = "CITES") -> None:
    driver = get_neo4j_driver()
    if not driver:
        return
    with driver.session() as session:
        session.run(
            "MERGE (a:LegalNode {node_id: $from_id}) "
            "MERGE (b:LegalNode {node_id: $to_id}) "
            "MERGE (a)-[r:%s]->(b)"
            % relation,
            from_id=from_node_id,
            to_id=to_node_id,
        )


def ingest_statute(node_id: str, title: str, text: str, parent_node_id: str | None = None, source_reference: str | None = None) -> LegalNode:
    clean_text = scrub_pii(resolve_coreferences(text, [title]))
    node = LegalNode(
        node_id=node_id,
        node_type="statute",
        title=title,
        text=clean_text,
        sha256_hash=compute_sha256(clean_text),
        timestamp=datetime.datetime.utcnow(),
        is_good_law=True,
        is_latest=True,
        source_reference=source_reference,
    )
    if parent_node_id:
        with SessionLocal() as session:
            parent = session.scalar(select(LegalNode).filter_by(node_id=parent_node_id))
            if parent:
                node.parent = parent
    node = upsert_node(node)
    index_to_pinecone(node)
    if parent_node_id:
        create_neo4j_edge(node.node_id, parent_node_id, relation="PART_OF")
    return node


def ingest_case(node_id: str, title: str, text: str, citations: list[dict[str, str]] = None, source_reference: str | None = None) -> LegalNode:
    clean_text = scrub_pii(resolve_coreferences(text, [title]))
    node = LegalNode(
        node_id=node_id,
        node_type="case",
        title=title,
        text=clean_text,
        sha256_hash=compute_sha256(clean_text),
        timestamp=datetime.datetime.utcnow(),
        is_good_law=True,
        is_latest=True,
        source_reference=source_reference,
    )
    node = upsert_node(node)
    index_to_pinecone(node)
    if citations:
        for citation in citations:
            create_neo4j_edge(node.node_id, citation["target_node_id"], relation=citation.get("relation", "CITES"))
    return node
