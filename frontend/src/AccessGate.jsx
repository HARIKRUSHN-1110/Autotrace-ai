import { useState, useEffect } from "react";

const API_BASE = (
  import.meta.env.VITE_API_BASE_URL || ""
).replace(/\/+$/, "");

const TOKEN_KEY = "autotrace-demo-token";

export async function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = sessionStorage.getItem(TOKEN_KEY);

  if (token && !headers.has("X-AutoTrace-Token")) {
    headers.set("X-AutoTrace-Token", token);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 401 && API_BASE) {
    sessionStorage.removeItem(TOKEN_KEY);
    window.dispatchEvent(new Event("autotrace-unauthorized"));
  }

  return response;
}

export default function AccessGate({ children }) {
  const [unlocked, setUnlocked] = useState(
    !API_BASE || Boolean(sessionStorage.getItem(TOKEN_KEY))
  );

  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const lock = () => setUnlocked(false);

    window.addEventListener("autotrace-unauthorized", lock);

    return () => {
      window.removeEventListener("autotrace-unauthorized", lock);
    };
  }, []);

  async function unlock(event) {
    event.preventDefault();

    setLoading(true);
    setError("");

    try {
      const response = await apiFetch("/api/access", {
        headers: {
          "X-AutoTrace-Token": code.trim(),
        },
      });

      if (!response.ok) {
        throw new Error(
          response.status === 401
            ? "Invalid access code."
            : "Unable to connect to the backend."
        );
      }

      const data = await response.json();

      if (!data.authorized) {
        throw new Error("Access could not be verified.");
      }

      sessionStorage.setItem(TOKEN_KEY, code.trim());
      setUnlocked(true);

    } catch (err) {
      setError(err.message);

    } finally {
      setLoading(false);
    }
  }

  if (unlocked) return children;

  return (
    <main style={{
      minHeight: "100vh",
      display: "grid",
      placeItems: "center",
      background: "#111317",
      color: "#f0f2f5",
      padding: "24px"
    }}>
      <form
        onSubmit={unlock}
        style={{
          width: "100%",
          maxWidth: "400px",
          padding: "32px",
          background: "#181c22",
          border: "1px solid #30363d",
          borderRadius: "16px",
          display: "grid",
          gap: "16px"
        }}
      >
        <h1>
          AutoTrace <span style={{ color: "#c5f477" }}>AI</span>
        </h1>

        <p>Enter your access code to open the engineering workspace.</p>

        <label htmlFor="access-code">Access code</label>

        <input
          id="access-code"
          type="password"
          value={code}
          onChange={event => setCode(event.target.value)}
          required
        />

        {error && (
          <p role="alert" style={{ color: "#ff8080" }}>
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={loading || !code.trim()}
          style={{
            background: "#c5f477",
            color: "#111317",
            padding: "12px",
            borderRadius: "8px",
            border: "none",
            cursor: "pointer",
            fontWeight: 600
          }}
        >
          {loading ? "Connecting..." : "Open workspace"}
        </button>
      </form>
    </main>
  );
}