import { BrowserRouter, Routes, Route, Link, useLocation } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import SignIn from "./pages/SignIn";
import SignUp from "./pages/SignUp";
import Profile from "./pages/Profile";
import Chatstream from "./pages/Chatstream.jsx";
import "./chat.css";
import { useEffect } from "react";
import Dashboard from "./pages/Dashboard";

function TopNav() {
  const { token, user, logout } = useAuth();
  const loc = useLocation();
  return (
    <div className="topnav">
      <div className="brand">
        <span>AI Tutor</span>
      </div>
      <div className="nav-actions">
        <Link className="btn" to="/dashboard">Dashboard</Link>
        {token ? (
          <>
            <Link className="btn" to="/chat-stream">Chat</Link>
            <Link className="btn" to="/profile">{user?.full_name || "Profile"}</Link>
            <button className="btn" onClick={logout}>Logout</button>
          </>
        ) : (
          <>
            <Link className="btn" to="/signin" state={{ from: loc.pathname }}>Sign In</Link>
            <Link className="btn primary" to="/signup">Sign Up</Link>
          </>
        )}
      </div>
    </div>
  );
}

function Home() {
  return (
    <div className="card" style={{ padding: 32, overflow:"hidden", position:"relative" }}>
      <div style={{ position:"absolute", inset: -2, background:"radial-gradient(600px 300px at 10% 0%, rgba(124,58,237,.15), rgba(6,182,212,.05) 60%, rgba(0,0,0,0) 61%)", pointerEvents:"none" }} />
      <h1 style={{ margin:"0 0 8px", fontSize: 36 }}>Learn faster with AI Tutor</h1>
      <p className="helper" style={{ fontSize: 16 }}>Streaming chat, voice replies, and an avatar-ready classroom.</p>
      <div style={{ display:"flex", gap:12, marginTop: 18, flexWrap:"wrap" }}>
        <Link className="btn primary" to="/chat-stream">Start Chatting</Link>
        <Link className="btn" to="/signup">Create Account</Link>
      </div>
      <div style={{ display:"grid", gridTemplateColumns:"repeat(3,1fr)", gap:12, marginTop: 22 }}>
        <div className="card" style={{ padding:16 }}>
          <div style={{ fontWeight:700, marginBottom:6 }}>Voice-enabled</div>
          <div className="helper">Talk naturally and hear replies with server audio.</div>
        </div>
        <div className="card" style={{ padding:16 }}>
          <div style={{ fontWeight:700, marginBottom:6 }}>Structured Answers</div>
          <div className="helper">Get summaries, steps, and examples formatted cleanly.</div>
        </div>
        <div className="card" style={{ padding:16 }}>
          <div style={{ fontWeight:700, marginBottom:6 }}>Avatar-ready</div>
          <div className="helper">Plug your virtual avatar into the right pane.</div>
        </div>
      </div>
    </div>
  );
}

function AvatarPreloader() {
  // Use env URL if provided, fall back to a local path
  const url = import.meta.env.VITE_AVATAR_URL || "/WebGL/index.html";
  console.log('[App] Avatar URL:', url);
  // Eagerly mount WebGL iframe offscreen; not display:none to avoid deferring load
  // Use a decent size to avoid heavy throttling by some browsers
  return (
    <div id="avatar-preload-host" style={{ position:"absolute", width:640, height:360, overflow:"hidden", left:-9999, top:-9999 }}>
      <iframe
        id="avatar-preload-iframe"
        title="Avatar Preload"
        src={url}
        loading="eager"
        fetchPriority="high"
        style={{ width:"100%", height:"100%", border:0, background:"#000" }}
        allow="autoplay; microphone; camera; fullscreen"
        sandbox="allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox allow-top-navigation allow-forms"
        onLoad={() => {
          console.log('[App] Avatar iframe loaded successfully');
        }}
        onError={(e) => {
          console.error('[App] Avatar iframe failed to load:', e);
        }}
      />
    </div>
  );
}

export default function App() {
  // Seed a default avatar URL for preload if provided via env
  useEffect(() => {
    try {
      const def = import.meta.env.VITE_DEFAULT_AVATAR_URL;
      if (def) localStorage.setItem("default_avatar_url", def);
    } catch {}
  }, []);
  // Globally relay first interactions (even on SignIn) to unlock iframe audio
  useEffect(() => {
    const sendUnlock = () => {
      console.log("[App] Sending unlock_audio message to avatar iframe");
      try {
        const pre = document.getElementById("avatar-preload-iframe");
        if (pre) {
          pre.contentWindow?.postMessage({ type: "unlock_audio" }, "*");
          console.log("[App] unlock_audio message sent successfully");
        } else {
          console.warn("[App] Avatar iframe not found");
        }
      } catch (e) {
        console.error("[App] Failed to send unlock_audio message:", e);
      }
    };
    const onPointer = () => { 
      console.log("[App] Pointer down event detected");
      sendUnlock(); 
      document.removeEventListener("pointerdown", onPointer, { once:true }); 
    };
    const onKey = () => { 
      console.log("[App] Key down event detected");
      sendUnlock(); 
      document.removeEventListener("keydown", onKey, { once:true }); 
    };
    const onTouch = () => { 
      console.log("[App] Touch start event detected");
      sendUnlock(); 
      document.removeEventListener("touchstart", onTouch, { once:true }); 
    };
    document.addEventListener("pointerdown", onPointer, { once:true });
    document.addEventListener("keydown", onKey, { once:true });
    document.addEventListener("touchstart", onTouch, { once:true });
    return () => {
      document.removeEventListener("pointerdown", onPointer, { once:true });
      document.removeEventListener("keydown", onKey, { once:true });
      document.removeEventListener("touchstart", onTouch, { once:true });
    };
  }, []);
  return (
    <BrowserRouter>
      <div className="app-shell">
        <AvatarPreloader />
        <TopNav />
        <Routes>
          <Route path="/dashboard" element={
            <ProtectedRoute>
              <Dashboard />
            </ProtectedRoute>
          } />
          <Route path="/signin" element={<SignIn />} />
          <Route path="/signup" element={<SignUp />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/chat-stream" element={
            <ProtectedRoute>
              <Chatstream />
            </ProtectedRoute>
          } />
        </Routes>
      </div>
    </BrowserRouter>
  );
}
