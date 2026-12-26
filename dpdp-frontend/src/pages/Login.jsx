import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import API from "../services/api";

export default function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    API.get("/auth/mode").then(r => setMode(r.data.mode))
      .catch(() => setError("Cannot connect to the backend."));
  }, []);
  useEffect(() => { if (user) navigate("/dashboard", { replace: true }); }, [user, navigate]);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try { await login(mode === "local" ? { demo: true } : { username, password }); }
    catch (err) { setError(err.response?.data?.detail || "Unable to sign in."); }
    finally { setPassword(""); setBusy(false); }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-indigo-900 via-purple-900 to-black">
      <form onSubmit={submit} className="backdrop-blur-lg bg-white/10 border border-white/20 p-10 rounded-2xl shadow-2xl w-96 text-white">
        <h1 className="text-3xl font-bold text-center mb-4">DPDP Policy Review</h1>
        <p className="text-gray-300 text-center mb-6">Policy evidence and alignment analysis</p>
        {mode === "local" && <p className="text-sm text-amber-200 mb-4">Local demonstration mode — use only on your own computer.</p>}
        {mode === "production" && <>
          <label className="block mb-3">Username
            <input autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} required className="w-full rounded bg-white/10 p-2 mt-1" />
          </label>
          <label className="block mb-4">Password
            <input type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} required className="w-full rounded bg-white/10 p-2 mt-1" />
          </label>
        </>}
        {error && <p role="alert" className="mb-4 text-red-200">{error}</p>}
        <button disabled={busy || !mode} className="w-full bg-indigo-600 rounded-lg py-3 disabled:opacity-50">
          {busy ? "Signing in…" : mode === "local" ? "Open local demo" : "Sign in"}
        </button>
      </form>
    </div>
  );
}
