import React, { createContext, useContext, useEffect, useRef, useState, useCallback } from "react";
// If you have an Auth context that exposes a JWT token, import it. Otherwise replace token logic.
import { useAuth } from "../context/AuthContext"; // adjust if different

const WSContext = createContext(null);
export const useWS = () => useContext(WSContext);

export function WSProvider({ children }) {
  const { token } = useAuth?.() || { token: null }; // fallback if no AuthContext
  const wsRef = useRef(null);
  const queueRef = useRef([]);
  const [connected, setConnected] = useState(false);
  const [messages, setMessages] = useState([]);
  const [audio, setAudio] = useState(null); // { url, format, provider }
  const [streamGate, setStreamGate] = useState({ hold: false }); // no gating for faster perceived latency
  const [selSig, setSelSig] = useState(() => {
    try {
      const c = localStorage.getItem("tutor_clazz") || "";
      const s = localStorage.getItem("tutor_subject") || "";
      const t = localStorage.getItem("tutor_topic") || "";
      return `${c}|${s}|${t}`;
    } catch { return "||"; }
  });

  const connect = useCallback(() => {
    if (!token) return; // must have a token for your /agent/ws
    if (wsRef.current && [WebSocket.OPEN, WebSocket.CONNECTING].includes(wsRef.current.readyState)) return;

    // Resolve WS base (env first, else infer from current origin)
    const base = import.meta.env.VITE_WS_BASE_URL || `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}`;
    const preset = import.meta.env.VITE_TUTOR_VOICE || "in_male"; // us_female, us_male, uk_female, uk_male, in_female, in_male
    console.log("[WS] VITE_TUTOR_VOICE from env:", import.meta.env.VITE_TUTOR_VOICE);
    console.log("[WS] Using preset:", preset);
    const clazz = encodeURIComponent(localStorage.getItem("tutor_clazz") || "");
    const subject = encodeURIComponent(localStorage.getItem("tutor_subject") || "");
    const topic = encodeURIComponent(localStorage.getItem("tutor_topic") || "");
    
    // Log all parameters for debugging
    console.log("[WS] Voice parameters:", {
      envVoice: import.meta.env.VITE_TUTOR_VOICE,
      preset: preset,
      clazz: clazz,
      subject: subject,
      topic: topic
    });
    
    const url = `${base}/agent/ws?token=${encodeURIComponent(token)}&voice=${encodeURIComponent(preset)}&clazz=${clazz}&subject=${subject}&topic=${topic}`;
    
    console.log("[WS] Connecting with full URL:", url);
    console.log("[WS] Voice parameter in URL:", preset);

    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
      // Clear any prior in-memory messages on a fresh connection
      setMessages([]);
      while (queueRef.current.length) ws.send(queueRef.current.shift());
    };
    ws.onclose = () => setConnected(false);
    ws.onerror = () => { try { ws.close(); } catch {} };

    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data);

        if (msg.type === "ready") {
          // optional: could set some state with user/class if you want
          return;
        }

        if (msg.type === "token") {
          // Stream tokens immediately for responsiveness
          setMessages(prev => {
            const cp = prev.slice();
            const last = cp[cp.length - 1];
            if (last?.role === "assistant_stream") last.content += msg.content || "";
            else cp.push({ role: "assistant_stream", content: msg.content || "" });
            return cp;
          });
          return;
        }

        if (msg.type === "final") {
          // remove stream bubble, add structured final
          setMessages(prev => prev.filter(m => m.role !== "assistant_stream").concat({ role: "assistant", content: msg.json || msg.text }));
          return;
        }

        if (msg.type === "audio_url") {
          // Forward to consumers
          // Fix: Ensure the audio URL is properly formatted
          const audioUrl = msg.url;
          console.log('[WSProvider] Received audio URL:', audioUrl);
          setAudio({ url: audioUrl, format: msg.format, provider: msg.provider });
          return;
        }

        if (msg.type === "error") {
          console.error("[WS error]", msg.message);
          return;
        }
      } catch {
        // ignore bad frames
      }
    };
  }, [token, selSig]);

  useEffect(() => {
    connect();
    // IMPORTANT: do NOT close on unmount — provider stays mounted at app root
  }, [connect]);

  // Detect selection changes (even within same tab) and force reconnect with new params
  useEffect(() => {
    const readSig = () => {
      try {
        const c = localStorage.getItem("tutor_clazz") || "";
        const s = localStorage.getItem("tutor_subject") || "";
        const t = localStorage.getItem("tutor_topic") || "";
        return `${c}|${s}|${t}`;
      } catch { return "||"; }
    };
    let prev = readSig();
    const id = setInterval(() => {
      const now = readSig();
      if (now !== prev) {
        prev = now;
        setSelSig(now);
        try { if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) wsRef.current.close(); } catch {}
      }
    }, 800);
    return () => clearInterval(id);
  }, []);

  const sendUserText = useCallback((text) => {
    const payload = JSON.stringify({ type: "user_message", text });
    if (wsRef.current?.readyState === WebSocket.OPEN) wsRef.current.send(payload);
    else queueRef.current.push(payload);
    setMessages(prev => prev.concat({ role: "user", content: text }));
  }, []);

  return (
    <WSContext.Provider value={{ connected, messages, setMessages, sendUserText, audio }}>
      {children}
    </WSContext.Provider>
  );
}
