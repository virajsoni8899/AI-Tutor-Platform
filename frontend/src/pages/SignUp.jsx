import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import ClassSelect from "../components/ClassSelect";

export default function SignUp() {
  const { signup } = useAuth();
  const nav = useNavigate();
  const [form, setForm] = useState({ email: "", password: "", full_name: "", clazz: "" });
  const [error, setError] = useState("");

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await signup(form);
      // after signup, send them to sign in
      nav("/signin");
    } catch (err) {
      setError(err?.response?.data?.detail || "Signup failed");
    }
  };

  return (
    <div className="app-shell" style={{ maxWidth: 520 }}>
      <div className="card" style={{ padding: 24 }}>
        <h2 style={{ marginTop: 0 }}>Create your account</h2>
        <p className="helper">Join the premium AI Tutor experience.</p>
        <form onSubmit={onSubmit} style={{ marginTop: 12, display:"grid", gap:12 }}>
          <div className="field">
            <label>Email</label>
            <input className="input" required type="email" value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div className="field">
            <label>Password (min 8 chars)</label>
            <input className="input" required minLength={8} type="password" value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </div>
          <div className="field">
            <label>Full name (optional)</label>
            <input className="input" type="text" value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </div>

          <ClassSelect value={form.clazz} onChange={(v) => setForm({ ...form, clazz: v })} />

          {error && <div style={{ color: "#ef4444" }}>{error}</div>}

          <button className="btn primary" type="submit">Create account</button>
        </form>
        <p className="helper" style={{ marginTop: 12 }}>
          Already have an account? <Link to="/signin">Sign in</Link>
        </p>
      </div>
    </div>
  );
}
