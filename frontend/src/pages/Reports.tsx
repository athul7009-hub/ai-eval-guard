import { useEffect, useState } from "react";
import { api } from "../api";

export function ReportsPage() {
  const [format, setFormat] = useState<"markdown" | "json">("markdown");
  const [content, setContent] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    setError("");
    api
      .get<any>(`/api/v1/reports/export?fmt=${format}`)
      .then((res) => setContent(typeof res === "string" ? res : JSON.stringify(res, null, 2)))
      .catch((e) => setError(e.message));
  }, [format]);

  function download() {
    const ext = format === "markdown" ? "md" : "json";
    const blob = new Blob([content], { type: format === "markdown" ? "text/markdown" : "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `evalguard-report.${ext}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Reproducible Reports</h1>
          <p>Export auditable evaluation and security assessment reports in Markdown or JSON with dataset checksums.</p>
        </div>
        <div className="row">
          <button className={`btn ${format === "markdown" ? "" : "btn-secondary"}`} onClick={() => setFormat("markdown")}>
            Markdown
          </button>
          <button className={`btn ${format === "json" ? "" : "btn-secondary"}`} onClick={() => setFormat("json")}>
            JSON
          </button>
          <button className="btn" onClick={download} disabled={!content}>
            Download Report
          </button>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      <div className="card">
        <div className="code-block" style={{ maxHeight: 620 }}>
          {content || "Loading report..."}
        </div>
      </div>
    </div>
  );
}
