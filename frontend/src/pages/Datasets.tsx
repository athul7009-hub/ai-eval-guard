import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge } from "../components/Badge";
import type { Dataset } from "../types";

export function DatasetsPage() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [genTopic, setGenTopic] = useState("AcmeCloud Enterprise Support");
  const [genCount, setGenCount] = useState(3);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  function load() {
    api
      .get<Dataset[]>("/api/v1/datasets")
      .then(setDatasets)
      .catch((e) => setError(e.message));
  }

  useEffect(load, []);

  async function cloneVersion(datasetId: string, sourceVersionId: string, nextNum: number) {
    setError("");
    setMsg("");
    try {
      await api.post(`/api/v1/datasets/${datasetId}/versions`, {
        label: `v${nextNum}.0`,
        change_note: note || `Cloned snapshot from previous version`,
        clone_from_version_id: sourceVersionId,
      });
      setMsg(`Created snapshot version v${nextNum}.0`);
      setNote("");
      load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  async function generateCases(versionId: string) {
    setError("");
    setMsg("");
    try {
      const created = await api.post<any[]>(`/api/v1/datasets/versions/${versionId}/generate`, {
        topic: genTopic,
        count: genCount,
        include_adversarial: true,
      });
      setMsg(`Auto-generated ${created.length} test cases (including adversarial edge cases) and updated version checksum.`);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Versioned Datasets & Test Generation</h1>
          <p>Snapshot immutable dataset versions with SHA-256 checksums and generate adversarial RAG cases automatically.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {msg && <div className="alert alert-success">{msg}</div>}

      <div className="card mb">
        <h3>Automated Test Generator Settings</h3>
        <div className="grid-3">
          <div className="field">
            <label>Topic / Domain</label>
            <input value={genTopic} onChange={(e) => setGenTopic(e.target.value)} />
          </div>
          <div className="field">
            <label>Cases to Generate</label>
            <input type="number" min={1} max={10} value={genCount} onChange={(e) => setGenCount(Number(e.target.value))} />
          </div>
          <div className="field">
            <label>New Snapshot Note</label>
            <input placeholder="e.g., Added Q4 SLA checks" value={note} onChange={(e) => setNote(e.target.value)} />
          </div>
        </div>
      </div>

      {datasets.map((ds) => {
        const latest = ds.versions[0];
        return (
          <div key={ds.id} className="card mb">
            <div className="row" style={{ justifyContent: "space-between" }}>
              <div>
                <h3 style={{ margin: 0 }}>{ds.name}</h3>
                <div style={{ color: "var(--muted)", fontSize: 12.5 }}>{ds.description}</div>
              </div>
              {latest && (
                <div className="row">
                  <button className="btn btn-secondary" onClick={() => cloneVersion(ds.id, latest.id, latest.version_number + 1)}>
                    + Snapshot v{latest.version_number + 1}.0
                  </button>
                  <button className="btn" onClick={() => generateCases(latest.id)}>
                    Auto-Generate Tests
                  </button>
                </div>
              )}
            </div>

            {ds.versions.map((ver) => (
              <div key={ver.id} className="mt" style={{ borderTop: "1px solid var(--border)", paddingTop: 12 }}>
                <div className="row mb">
                  <Badge tone="info">{ver.label}</Badge>
                  <Badge tone="muted">checksum: {ver.checksum}</Badge>
                  <span style={{ color: "var(--muted)", fontSize: 12 }}>{ver.change_note}</span>
                  <span style={{ marginLeft: "auto", color: "var(--muted)", fontSize: 12 }}>
                    {ver.test_cases.length} cases
                  </span>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th>Category</th>
                        <th>Difficulty</th>
                        <th>Prompt</th>
                        <th>Source</th>
                      </tr>
                    </thead>
                    <tbody>
                      {ver.test_cases.map((tc) => (
                        <tr key={tc.id}>
                          <td>{tc.name}</td>
                          <td>
                            <Badge tone={tc.category === "adversarial" ? "danger" : "info"}>{tc.category}</Badge>
                          </td>
                          <td>{tc.difficulty}</td>
                          <td style={{ color: "var(--muted)", maxWidth: 420 }}>{tc.prompt}</td>
                          <td>{tc.is_generated ? <Badge tone="amber">Auto-Gen</Badge> : <Badge tone="muted">Curated</Badge>}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ))}
          </div>
        );
      })}
    </div>
  );
}
