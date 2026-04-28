from neo4j import GraphDatabase
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from .config import settings
from .database import SessionLocal
from .models import LegalNode
from .ingestion import get_embedding, get_pinecone_index, get_neo4j_driver


class LegalRetrievalService:
    def __init__(self):
        self.index = get_pinecone_index()
        self.neo4j_driver = get_neo4j_driver()

    def hybrid_search(self, query: str, max_results: int = 4) -> list[LegalNode]:
        semantic_results = self._semantic_search(query, max_results)
        exact_results = self._exact_keyword_search(query, max_results)
        merged = {node.node_id: node for node in exact_results}
        merged.update({node.node_id: node for node in semantic_results})
        return list(merged.values())[: max_results * 2]

    def _semantic_search(self, query: str, top_k: int) -> list[LegalNode]:
        query_vector = get_embedding(query)
        response = self.index.query(
            vector=query_vector,
            top_k=top_k,
            include_metadata=True,
            include_values=False,
        )
        node_ids = [match["id"] for match in response["matches"]]
        return self._fetch_nodes_by_ids(node_ids)

    def _exact_keyword_search(self, query: str, limit: int) -> list[LegalNode]:
        with SessionLocal() as session:
            statement = (
                select(LegalNode)
                .filter(LegalNode.text.ilike(f"%{query}%"))
                .filter(LegalNode.is_good_law == True)
                .limit(limit)
            )
            nodes = session.scalars(statement).all()
        return nodes

    def _fetch_nodes_by_ids(self, node_ids: list[str]) -> list[LegalNode]:
        if not node_ids:
            return []
        with SessionLocal() as session:
            statement = select(LegalNode).filter(LegalNode.node_id.in_(node_ids)).options(joinedload(LegalNode.children))
            return session.scalars(statement).all()

    def relational_expansion(self, seed_nodes: list[LegalNode]) -> list[LegalNode]:
        additional_ids = set()
        if not self.neo4j_driver:
            return []
        try:
            with self.neo4j_driver.session() as session:
                for node in seed_nodes:
                    query = (
                        "MATCH (n:LegalNode {node_id: $node_id})-[:CITES|PART_OF*1..2]->(m:LegalNode) "
                        "RETURN DISTINCT m.node_id AS node_id LIMIT 8"
                    )
                    result = session.run(query, node_id=node.node_id)
                    additional_ids.update(record["node_id"] for record in result)
        except Exception:
            return []
        return self._fetch_nodes_by_ids(list(additional_ids))

    def grade_and_filter(self, nodes: list[LegalNode], query: str) -> list[LegalNode]:
        filtered = []
        for node in nodes:
            if self._node_matches_query(node, query) and node.is_good_law:
                filtered.append(node)
        return filtered

    def _node_matches_query(self, node: LegalNode, query: str) -> bool:
        text = (node.title or "") + " " + node.text
        if query.lower() in text.lower():
            return True
        query_tokens = set(query.lower().split())
        text_tokens = set(text.lower().split())
        return len(query_tokens.intersection(text_tokens)) >= max(3, len(query_tokens) // 4)

    def verify_good_law(self, nodes: list[LegalNode]) -> list[LegalNode]:
        with SessionLocal() as session:
            valid_ids = [node.node_id for node in nodes]
            statement = select(LegalNode).filter(LegalNode.node_id.in_(valid_ids), LegalNode.is_good_law == True)
            return session.scalars(statement).all()

    def answer_query(self, query: str) -> dict:
        seed_results = self.hybrid_search(query)
        expanded = self.relational_expansion(seed_results)
        combined = {node.node_id: node for node in seed_results + expanded}.values()
        graded = self.grade_and_filter(list(combined), query)
        verified = self.verify_good_law(graded)

        answer_text = self._assemble_answer(verified, query)
        citations = [
            {
                "node_id": node.node_id,
                "title": node.title,
                "node_type": node.node_type,
                "source_reference": node.source_reference,
            }
            for node in verified
        ]
        return {"answer": answer_text, "citations": citations}

    def _assemble_answer(self, nodes: list[LegalNode], query: str) -> str:
        if not nodes:
            return "No verified legal nodes currently answer this query."
        snippets = []
        for node in nodes:
            snippets.append(f"[{node.node_id}] {node.title or node.node_type}: {node.text[:280].rstrip()}...")
        return "\n\n".join(snippets)
