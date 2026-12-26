import Sidebar from "../components/Sidebar";
import { useEffect, useState } from "react";
import API from "../services/api";

function UploadPolicy() {

  const [file, setFile] = useState(null);
  const [urlEnabled, setUrlEnabled] = useState(false);
  useEffect(() => { API.get("/auth/mode").then(r => setUrlEnabled(Boolean(r.data.url_fetch_enabled))).catch(() => {}); }, []);
  const [url, setUrl] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // File Upload Analysis
  const handleUpload = async () => {

    if (!file) {
      setError("Please upload a file");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    try {
      setLoading(true);
      setError(null);
      setResult(null);

      const response = await API.post("/analyze-policy", formData);

      if (response.data.error) {
        setError(response.data.error);
      } else {
        setResult(response.data);
      }

    } catch (err) {
      console.error(err);
      setError(err.response?.data?.detail || "Error analyzing policy file. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  // URL Analysis
  const handleURLAnalysis = async () => {

    if (!url) {
      setError("Enter website URL");
      return;
    }

    try {
      setLoading(true);
      setError(null);
      setResult(null);

      const formData = new FormData();
      formData.append("website_url", url);

      const response = await API.post("/check-compliance/", formData);

      if (response.data.error || response.data.detail) {
        setError(response.data.detail || response.data.error || "Analysis failed");
      } else {
        // Normalize response format from /check-compliance/ to match frontend expectations
        const data = response.data;
        setResult({
          overall_score: data.compliance_score ?? data.overall_score ?? 0,
          risk_level: data.risk_level ?? "Unknown",
          missing_clauses: data.missing_clauses ?? [],
          recommendations: data.recommendations ?? [],
          graph_path: data.graph_path ?? "",
          section_analysis: data.section_analysis ?? {},
          explanations: data.explanations ?? [],
          report_download_endpoint: data.report_download_endpoint,
          disclaimer: data.disclaimer,
          checklist_version: data.checklist_version,
          checklist_count: data.checklist_count,
          scored_count: data.scored_count
        });
      }

    } catch (err) {
      console.error("Full error:", err);
      let msg = "Error analyzing URL. Please check the URL and try again.";
      if (err.response) {
        // Server responded with error status
        const data = err.response.data;
        msg = data?.detail || data?.error || JSON.stringify(data) || `Server error ${err.response.status}`;
      } else if (err.request) {
        // Request made but no response (network/CORS/timeout)
        msg = "The server did not respond. Please retry after it starts.";
      } else if (err.message) {
        msg = err.message;
      }
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

  // Download Report
  const handleDownloadReport = () => {
    if (result?.report_download_endpoint) window.open(`${API_BASE}${result.report_download_endpoint}`, "_blank", "noopener");
  };

  return (

    <div className="flex">

      {/* Sidebar */}

      <Sidebar />

      {/* Main Content */}

      <div className="ml-64 p-10 w-full bg-gray-100 dark:bg-gray-900 dark:text-gray-100 min-h-screen">

        <h1 className="text-3xl font-bold mb-8">
          DPDP Act 2023 Compliance Checker
        </h1>

        {/* Upload Section */}

        <div className="glass p-6 rounded-xl shadow mb-6">

          <h2 className="text-lg font-semibold mb-3">
            Upload Privacy Policy File
          </h2>
          <p className="text-sm mb-3">TXT or text-bearing PDF, up to 5 MiB. Use synthetic or public policies only; reports may contain policy excerpts.</p>

          <input
            type="file"
            accept=".txt,.pdf"
            onChange={(e) => setFile(e.target.files[0])}
          />

          <button
            className="ml-4 bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded"
            disabled={loading}
            onClick={handleUpload}
          >
            Analyze File
          </button>

        </div>

        {/* URL Analysis */}

        {urlEnabled ? <div className="glass p-6 rounded-xl shadow mb-6">

          <h2 className="text-lg font-semibold mb-3">
            Analyze Website Privacy Policy URL
          </h2>

          <input
            type="text"
            placeholder="Enter privacy policy URL"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            className="border p-2 w-96 rounded"
          />

          <button
            className="ml-4 bg-green-600 hover:bg-green-700 text-white px-4 py-2 rounded"
            disabled={loading}
            onClick={handleURLAnalysis}
          >
            Analyze URL
          </button>

        </div> : <p className="mb-6 text-sm">URL scanning is disabled on this hosted instance. Upload a public or synthetic policy file instead.</p>}

        {/* Loading */}
          {loading && (
          <div className="bg-blue-100 dark:bg-blue-900 border-l-4 border-blue-500 dark:border-blue-300 text-blue-700 dark:text-blue-200 p-4 mb-6 rounded">
            <div className="flex items-center">
              <div className="animate-spin rounded-full h-6 w-6 border-2 border-blue-500 border-t-transparent mr-3"></div>
              AI analyzing privacy policy... Please wait
            </div>
          </div>
        )}

        {/* Error */}
        {error && (
          <div className="bg-red-100 dark:bg-red-900 border-l-4 border-red-500 dark:border-red-300 text-red-700 dark:text-red-200 p-4 mb-6 rounded">
            <p className="font-semibold">Error</p>
            <p>{error}</p>
          </div>
        )}

        {/* Results */}

        {result && (

          <div className="glass p-6 rounded-xl shadow">

            {/* Score */}

            <h2 className="text-2xl font-bold mb-4">
              Policy alignment score: {result.overall_score ?? 0}%
            </h2>

            {/* Review priority (heuristic) */}

            <div className="mb-4">

              <p className="font-semibold mb-2">
                Review priority (heuristic)
              </p>

              {result.risk_level === "Low Risk" && (
                <div className="bg-gradient-to-r from-green-100 to-emerald-100 dark:from-emerald-900 border-l-4 border-green-500 dark:border-green-300 text-green-700 dark:text-green-200 p-3 rounded w-48">
                  Low Risk
                </div>
              )}

              {result.risk_level === "Medium Risk" && (
                <div className="bg-gradient-to-r from-yellow-100 to-amber-100 dark:from-amber-900 border-l-4 border-yellow-500 dark:border-yellow-300 text-yellow-700 dark:text-yellow-200 p-3 rounded w-48">
                  Medium Risk
                </div>
              )}

              {result.risk_level === "High Risk" && (
                <div className="bg-gradient-to-r from-red-100 to-rose-100 dark:from-rose-900 border-l-4 border-red-500 dark:border-red-300 text-red-700 dark:text-red-200 p-3 rounded w-48">
                  High Risk
                </div>
              )}

            </div>

            {/* Missing Clauses */}

            {result.missing_clauses && result.missing_clauses.length > 0 && (
              <>
                <h3 className="font-semibold mt-6">
                  Topics without a strong text match
                </h3>

                <ul className="list-disc ml-6 mt-2">

                  {result.missing_clauses.map((clause, index) => (

                    <li key={index} className="dark:text-gray-200">{clause}</li>

                  ))}

                </ul>
              </>
            )}

            {/* Recommendations */}

            {result.recommendations && result.recommendations.length > 0 && (
              <>
                <h3 className="font-semibold mt-6">
                  Manual review recommendations
                </h3>

                <ul className="list-disc ml-6 mt-2">

                  {result.recommendations.map((rec, index) => (

                    <li key={index}>{rec}</li>

                  ))}

                </ul>
              </>
            )}

            {/* Chart */}

            {result.checklist_count && <p className="text-sm">Checklist {result.checklist_version}: {result.scored_count} scored topics + {result.checklist_count - result.scored_count} contextual topics.</p>}
            {result.disclaimer && <p className="text-sm text-gray-600 dark:text-gray-300 my-4">{result.disclaimer}</p>}
            {!!result.explanations?.length && <div className="mt-6">
              <h2 className="text-xl font-semibold mb-3">Evidence excerpts for manual review</h2>
              {result.explanations.map(item => <div key={item.clause_title} className="border rounded p-3 my-2">
                <p className="font-semibold">{item.clause_title} ({item.section}) — {item.similarity_score}%</p>
                <p className="text-sm">{item.policy_sentence}</p>
                <p className="text-xs text-gray-500">{item.review_note}</p>
              </div>)}
            </div>}
            {result.graph_path && (
              <>
                <h3 className="text-xl font-bold mt-8">
                  Policy similarity chart
                </h3>

                <img
                  src={`${API_BASE}/${result.graph_path}`}
                  alt="Policy similarity chart"
                  className="mt-4 w-full max-w-3xl border rounded"
                />
              </>
            )}

            {/* Download Report Button */}
            <div className="mt-6 text-center">
              <button
                onClick={handleDownloadReport}
                className="bg-green-600 hover:bg-green-700 text-white px-6 py-3 rounded-lg font-semibold shadow-lg transition"
              >
                Download PDF Report
              </button>
            </div>

          </div>

        )}

      </div>

    </div>

  );

}

export default UploadPolicy;

