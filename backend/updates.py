import json
import time

from kafka import KafkaConsumer
from neo4j import GraphDatabase
from sqlalchemy import select, update

from .config import settings
from .database import SessionLocal
from .models import LegalNode
from .ingestion import get_neo4j_driver
from .utils import compute_sha256, extract_affected_sentences


def mock_statute_versioning(updated_statutes: dict[str, str]) -> list[str]:
    invalidated = []
    with SessionLocal() as session:
        for node_id, updated_text in updated_statutes.items():
            statement = select(LegalNode).filter_by(node_id=node_id, is_latest=True)
            current = session.scalar(statement)
            if not current:
                continue
            updated_hash = compute_sha256(updated_text)
            if updated_hash == current.sha256_hash:
                continue
            current.is_latest = False
            current.timestamp = current.timestamp
            current.is_good_law = False
            new_node = LegalNode(
                node_id=f"{node_id}:v{int(time.time())}",
                node_type=current.node_type,
                title=current.title,
                text=updated_text,
                sha256_hash=updated_hash,
                timestamp=current.timestamp,
                is_good_law=True,
                is_latest=True,
                parent_id=current.parent_id,
                source_reference=current.source_reference,
            )
            session.add(new_node)
            invalidated.append(node_id)
        session.commit()
    return invalidated


def handle_overrule_messages():
    consumer = KafkaConsumer(
        settings.KAFKA_TOPIC,
        bootstrap_servers=[settings.KAFKA_BOOTSTRAP_SERVERS],
        value_deserializer=lambda m: json.loads(m.decode("utf-8")),
        auto_offset_reset="earliest",
        enable_auto_commit=True,
    )
    driver = get_neo4j_driver()

    for message in consumer:
        payload = message.value
        target_id = payload.get("target_node_id")
        fragments = payload.get("affected_sentences", [])
        if not target_id:
            continue

        affected_node_ids = _trace_forward_neo4j(driver, target_id)
        _invalidate_affected_records(affected_node_ids, fragments)


def _trace_forward_neo4j(driver: GraphDatabase.driver, node_id: str) -> list[str]:
    query = (
        "MATCH (n:LegalNode {node_id: $node_id})-[:CITES*1..2]->(m:LegalNode) "
        "RETURN DISTINCT m.node_id AS node_id LIMIT 20"
    )
    with driver.session() as session:
        result = session.run(query, node_id=node_id)
        return [record["node_id"] for record in result]


def _invalidate_affected_records(node_ids: list[str], fragments: list[str]) -> None:
    if not node_ids or not fragments:
        return
    with SessionLocal() as session:
        statement = select(LegalNode).filter(LegalNode.node_id.in_(node_ids), LegalNode.is_good_law == True)
        for node in session.scalars(statement):
            matches = extract_affected_sentences(node.text, fragments)
            if matches:
                node.is_good_law = False
        session.commit()
