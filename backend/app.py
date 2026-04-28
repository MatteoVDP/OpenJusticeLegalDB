from flask import Flask, jsonify, request

from .ingestion import initialize_storage, ingest_case, ingest_statute
from .retrieval import LegalRetrievalService

app = Flask(__name__)
service = LegalRetrievalService()


def create_app():
    initialize_storage()
    return app


@app.route("/search", methods=["POST"])
def search():
    payload = request.json or {}
    query = payload.get("query", "").strip()
    if not query:
        return jsonify({"error": "query is required"}), 400
    result = service.answer_query(query)
    return jsonify(result)


@app.route("/ingest/statute", methods=["POST"])
def ingest_statute_route():
    payload = request.json or {}
    node_id = payload.get("node_id")
    title = payload.get("title")
    text = payload.get("text")
    parent_node_id = payload.get("parent_node_id")
    if not node_id or not title or not text:
        return jsonify({"error": "node_id, title, and text are required"}), 400
    node = ingest_statute(node_id=node_id, title=title, text=text, parent_node_id=parent_node_id)
    return jsonify({"node_id": node.node_id, "title": node.title, "is_good_law": node.is_good_law})


@app.route("/ingest/case", methods=["POST"])
def ingest_case_route():
    payload = request.json or {}
    node_id = payload.get("node_id")
    title = payload.get("title")
    text = payload.get("text")
    citations = payload.get("citations", [])
    if not node_id or not title or not text:
        return jsonify({"error": "node_id, title, and text are required"}), 400
    node = ingest_case(node_id=node_id, title=title, text=text, citations=citations)
    return jsonify({"node_id": node.node_id, "title": node.title, "is_good_law": node.is_good_law})


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=True)
