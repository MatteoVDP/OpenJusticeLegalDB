import { useState } from "react";

const sampleAuditTrail = [
  {
    node_id: "statute:UJL:1",
    title: "Open Justice Act, Section 1",
    summary: "This provision defines who may access public judicial records.",
  },
  {
    node_id: "case:UJL:2026-01",
    title: "OpenJustice v. State",
    summary: "The court confirmed that statutes with explicit legislative history remain good law.",
  },
];

export default function Home() {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const runSearch = async () => {
    setError(null);
    setResult(null);
    try {
      const response = await fetch("http://localhost:5000/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
      });
      const data = await response.json();
      if (!response.ok) {
        setError(data.error || "Search failed");
        return;
      }
      setResult(data);
    } catch (err) {
      setError("Unable to reach backend. Start Flask on port 5000.");
    }
  };

  return (
    <main style={{ fontFamily: "Arial, sans-serif", margin: "32px" }}>
      <h1>OpenJustice Legal RAG</h1>
      <p>A toy frontend mockup for legal retrieval, validity audits, and citation tracking.</p>

      <section style={{ marginTop: "24px" }}>
        <label htmlFor="query">Search query</label>
        <br />
        <input
          id="query"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g. judicial invalidation of statute section"
          style={{ width: "100%", padding: "10px", marginTop: "8px" }}
        />
        <button onClick={runSearch} style={{ marginTop: "12px", padding: "10px 16px" }}>
          Search
        </button>
      </section>

      {error && <div style={{ color: "red", marginTop: "18px" }}>{error}</div>}

      {result && (
        <section style={{ marginTop: "28px" }}>
          <h2>AI Response</h2>
          <pre style={{ background: "#f4f4f4", padding: "16px" }}>{result.answer}</pre>

          <h3>Audit Trail & Citations</h3>
          <ul>
            {result.citations.map((citation) => (
              <li key={citation.node_id} style={{ marginBottom: "12px" }}>
                <strong>{citation.title}</strong> (<code>{citation.node_id}</code>)
                <div>Type: {citation.node_type}</div>
                <div>Source: {citation.source_reference || "N/A"}</div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {!result && (
        <section style={{ marginTop: "28px" }}>
          <h2>Sample Audit Trail</h2>
          <ul>
            {sampleAuditTrail.map((item) => (
              <li key={item.node_id} style={{ marginBottom: "12px" }}>
                <strong>{item.title}</strong> (<code>{item.node_id}</code>)
                <p>{item.summary}</p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
