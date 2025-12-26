import { useState } from "react";
import { useAuth } from "../context/AuthContext";
import ClassSelect, { CLASS_OPTIONS } from "../components/ClassSelect";
import { Link } from "react-router-dom";

export default function Profile() {
  const { user, logout, updateClass } = useAuth();
  const [clazz, setClazz] = useState(user?.clazz || "");

  const onSave = async () => {
    if (!CLASS_OPTIONS.includes(clazz)) return;
    await updateClass(clazz);
    alert("Class updated");
  };

  if (!user) return <div className="app-shell"><div className="card" style={{ padding: 24 }}>No user loaded.</div></div>;

  return (
    <div className="app-shell" style={{ maxWidth: 640 }}>
      <div className="card" style={{ padding: 24 }}>
        <h2 style={{ marginTop: 0 }}>Profile</h2>
        <div className="helper">Manage your account details</div>

        <div style={{ marginTop: 12 }}>
          <p><b>Email:</b> {user.email}</p>
          {user.full_name ? <p><b>Name:</b> {user.full_name}</p> : null}
          <p><b>Current class:</b> {user.clazz}</p>
        </div>

        <div style={{ marginTop: 24, paddingTop: 16, borderTop: "1px solid var(--border)" }}>
          <h3 style={{ marginTop: 0 }}>Update class</h3>
          <ClassSelect value={clazz} onChange={setClazz} label="Select new class" />
          <button className="btn primary" onClick={onSave}>Save</button>
        </div>

        <div style={{ marginTop: 24, display:"flex", alignItems:"center", gap:12 }}>
          <button className="btn" onClick={logout}>Log out</button>
          <Link className="btn" to="/">Home</Link>
        </div>
      </div>
    </div>
  );
}
