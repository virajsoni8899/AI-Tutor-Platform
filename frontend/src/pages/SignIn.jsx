import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function SignIn() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await login(email, password);
      nav("/dashboard", {replace: true});
    } catch (err) {
      setError(err?.response?.data?.detail || "Login failed");
    }
  };

  return (
    <div className="app-shell" style={{ maxWidth: 520 }}>
      <div className="card" style={{ padding: 24 }}>
        <h2 style={{ marginTop: 0 }}>Welcome back</h2>
        <p className="helper">Sign in to continue your session.</p>
        <form onSubmit={onSubmit} style={{ marginTop: 12, display:"grid", gap:12 }}>
          <div className="field">
            <label>Email</label>
            <input className="input" required type="email" value={email}
              onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div className="field">
            <label>Password</label>
            <input className="input" required type="password" value={password}
              onChange={(e) => setPassword(e.target.value)} />
          </div>

          {error && <div style={{ color: "#ef4444" }}>{error}</div>}

          <button className="btn primary" type="submit">Sign in</button>
        </form>
        <p className="helper" style={{ marginTop: 12 }}>
          New here? <Link to="/signup">Create an account</Link>
        </p>
      </div>
    </div>
  );
}
