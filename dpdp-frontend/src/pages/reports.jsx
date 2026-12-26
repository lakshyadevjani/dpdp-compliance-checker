import { useEffect, useState } from "react";
import API from "../services/api";

function Reports() {

  const [reports, setReports] = useState([]);
  const [error, setError] = useState("");
  const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";
  async function clearHistory() {
    if (!window.confirm("Delete all stored scan summaries and reports?")) return;
    try { await API.post("/history/clear", {}); setReports([]); setError(""); }
    catch { setError("Unable to delete reports. Please retry."); }
  }

  useEffect(() => {

    const fetchReports = async () => {

      try {

        const response = await API.get("/reports-history");

        setReports(response.data);

      } catch (error) {

        console.error(error);

      }

    };

    fetchReports();

  }, []);

  return (

    <div className="p-10">

      <h1 className="text-2xl font-bold mb-6">
        Compliance Reports
      </h1>

      <p className="mb-3">Reports expire from available history after 24 hours; only the latest 100 are retained. Download needed reports before closing the demo.</p>
      {error && <p role="alert">{error}</p>}
      {reports.length > 0 && <button onClick={clearHistory} className="mb-4 text-red-700 underline">Clear stored reports</button>}
      {reports.length === 0 && (
        <p>No reports generated yet.</p>
      )}

      {reports.map((report, index) => (

        <div
          key={index}
          className="border rounded p-4 mb-4 bg-gray-50"
        >

          <p>
            <b>Policy File:</b> {report.filename}
          </p>

          <p>
            <b>Policy Alignment Score:</b> {report.score}%
          </p>

          <p>
            <b>Risk Indicator:</b> {report.risk}
          </p>

          <p>
            <b>Date:</b> {report.date}
          </p>
          {report.report_download_endpoint && <a className="text-blue-700 underline" href={API_BASE + report.report_download_endpoint} target="_blank" rel="noreferrer">Download PDF</a>}

        </div>

      ))}

    </div>

  );

}

export default Reports;