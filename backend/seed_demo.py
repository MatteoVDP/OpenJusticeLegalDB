import json

from sqlalchemy import delete

from backend.database import SessionLocal
from backend.ingestion import initialize_storage, ingest_case, ingest_statute
from backend.models import LegalNode
from backend.retrieval import LegalRetrievalService


def _clear_existing_demo_nodes():
    demo_ids = ["statute:UJL:1", "case:UJL:2026-01"]
    with SessionLocal() as session:
        session.execute(delete(LegalNode).where(LegalNode.node_id.in_(demo_ids)))
        session.commit()


def seed_demo_data():
    initialize_storage()
    _clear_existing_demo_nodes()

    statute = ingest_statute(
        node_id="statute:UJL:1",
        title="Open Justice Act §1",
        text=(
            "Section 1 of the Open Justice Act provides that courtroom records are presumed public unless a specific "
            "confidentiality exception applies. The statute explicitly preserves transparency for civil and criminal filings."
        ),
        source_reference="Open Justice Act 2026",
    )

    case = ingest_case(
        node_id="case:UJL:2026-01",
        title="OpenJustice v. State",
        text=(
            "The court reviewed the Open Justice Act §1 and held that public access should be maintained except when statutory "
            "exceptions apply. The case cites the Open Justice Act §1 as controlling precedent."
        ),
        citations=[{"target_node_id": statute.node_id, "relation": "CITES"}],
        source_reference="UJL Reporter 2026-01",
    )

    service = LegalRetrievalService()
    query = "Is courtroom transparency required under the Open Justice Act?"
    result = service.answer_query(query)

    print(json.dumps({
        "seed_statute": statute.node_id,
        "seed_case": case.node_id,
        "query": query,
        "result": result,
    }, indent=2))


if __name__ == "__main__":
    seed_demo_data()
