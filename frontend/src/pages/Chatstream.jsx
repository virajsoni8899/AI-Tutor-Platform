import React, { useEffect, useState, useRef } from "react";
import { useAuth } from "../context/AuthContext";
import { useWS } from "../ui/WSProvider";
import "../chat.css";

/**
 * Chatstream page
 */
export default function Chatstream() {
  const { user } = useAuth();
  const { connected, messages, sendUserText, audio } = useWS();
  const logRef = useRef(null);
  const avatarRef = useRef(null); // iframe ref to WebGL avatar
  const htmlAudioRef = useRef(null); // legacy fallback (disabled)
  const avatarReadyRef = useRef(false);
  const lastAudioUrlRef = useRef("");
  const currentBlobUrlRef = useRef("");

  const [input, setInput] = useState("");
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [notes, setNotes] = useState(() => {
    try { return JSON.parse(localStorage.getItem("tutor_notes") || "[]"); } catch { return []; }
  });
  const [noteDraft, setNoteDraft] = useState("");
  const [plan, setPlan] = useState(() => {
    try {
      const raw = localStorage.getItem("tutor_plan");
      return raw ? JSON.parse(raw) : [
        { t: "Revise last topic", d: false },
        { t: "Practice 5 questions", d: false },
        { t: "Review mistakes", d: false },
      ];
    } catch {
      return [
        { t: "Revise last topic", d: false },
        { t: "Practice 5 questions", d: false },
        { t: "Review mistakes", d: false },
      ];
    }
  });

  const apiHttpBase = (import.meta.env.VITE_API_BASE_URL || window.location.origin).replace(/\/$/, "");
  const sttEndpoint = `${apiHttpBase}${import.meta.env.VITE_STT_PATH || "/agent/stt"}`;
  const preferAvatarAudio = (import.meta.env.VITE_AVATAR_AUDIO_ONLY ?? "true") !== "false";

  useEffect(() => {
    // On mount, move the preloaded iframe into the banner if present
    try {
      const pre = document.getElementById("avatar-preload-iframe");
      const container = avatarRef.current;
      console.log('[Chatstream] Avatar container:', container);
      console.log('[Chatstream] Preloaded iframe:', pre);
      
      if (pre && container && pre.parentElement !== container) {
        // replace any existing children
        container.innerHTML = "";
        pre.style.width = "100%";
        pre.style.height = "100%";
        pre.style.border = "none";
        pre.style.background = "#000";
        container.appendChild(pre);
        console.log('[Chatstream] Moved avatar iframe to container');
      }
      
      // Listen for avatar_ready to confirm handshake
      const onMsg = (e) => {
        const data = e.data || {};
        console.log('[Chatstream] Received message:', data);
        
        if (data.type === "avatar_ready") {
          console.log('[Chatstream] Avatar is ready');
          avatarReadyRef.current = true;
          // if we already have a pending audio URL, resend it now
          const url = lastAudioUrlRef.current;
          if (url) {
            try {
              const iframe = (avatarRef.current && avatarRef.current.querySelector("iframe")) || document.getElementById("avatar-preload-iframe");
              console.log('[Chatstream] Sending pending audio to avatar');
              iframe?.contentWindow?.postMessage({ type: "unlock_audio" }, "*");
              iframe?.contentWindow?.postMessage({ type: "tts_play", url }, "*");
            } catch (err) {
              console.error('[Chatstream] Failed to send pending audio:', err);
            }
          }
        }
        if (data.type === "audio_unlocked") {
          console.log('[Chatstream] Audio unlocked in iframe');
          // Parent knows iframe can autoplay now
        }
      };
      window.addEventListener("message", onMsg);
      
      // Relay first user gesture from parent to iframe to unlock autoplay policies
      const relayUnlock = () => {
        console.log('[Chatstream] Relaying unlock to avatar');
        try {
          const iframe = (avatarRef.current && avatarRef.current.querySelector("iframe")) || document.getElementById("avatar-preload-iframe");
          const targetWin = iframe?.contentWindow;
          if (targetWin) {
            targetWin.postMessage({ type: "unlock_audio" }, "*");
            console.log('[Chatstream] Sent unlock_audio to avatar');
          } else {
            console.warn('[Chatstream] Avatar iframe not found for unlock');
          }
        } catch (err) {
          console.error('[Chatstream] Failed to relay unlock:', err);
        }
        document.removeEventListener("pointerdown", relayUnlock, { once: true });
      };
      document.addEventListener("pointerdown", relayUnlock, { once: true });
      
      // Also unlock on first keydown
      const relayUnlockKey = () => {
        console.log('[Chatstream] Relaying unlock (key) to avatar');
        try {
          const iframe = (avatarRef.current && avatarRef.current.querySelector("iframe")) || document.getElementById("avatar-preload-iframe");
          const targetWin = iframe?.contentWindow;
          if (targetWin) {
            targetWin.postMessage({ type: "unlock_audio" }, "*");
            console.log('[Chatstream] Sent unlock_audio to avatar (key)');
          } else {
            console.warn('[Chatstream] Avatar iframe not found for unlock (key)');
          }
        } catch (err) {
          console.error('[Chatstream] Failed to relay unlock (key):', err);
        }
        document.removeEventListener("keydown", relayUnlockKey, { once: true });
      };
      document.addEventListener("keydown", relayUnlockKey, { once: true });
      
      // Also unlock on first touchstart for mobile devices
      const relayUnlockTouch = () => {
        console.log('[Chatstream] Relaying unlock (touch) to avatar');
        try {
          const iframe = (avatarRef.current && avatarRef.current.querySelector("iframe")) || document.getElementById("avatar-preload-iframe");
          const targetWin = iframe?.contentWindow;
          if (targetWin) {
            targetWin.postMessage({ type: "unlock_audio" }, "*");
            console.log('[Chatstream] Sent unlock_audio to avatar (touch)');
          } else {
            console.warn('[Chatstream] Avatar iframe not found for unlock (touch)');
          }
        } catch (err) {
          console.error('[Chatstream] Failed to relay unlock (touch):', err);
        }
        document.removeEventListener("touchstart", relayUnlockTouch, { once: true });
      };
      document.addEventListener("touchstart", relayUnlockTouch, { once: true });
      
      return () => {
        window.removeEventListener("message", onMsg);
        document.removeEventListener("pointerdown", relayUnlock, { once: true });
        document.removeEventListener("keydown", relayUnlockKey, { once: true });
        document.removeEventListener("touchstart", relayUnlockTouch, { once: true });
      };
    } catch (err) {
      console.error('[Chatstream] Error in avatar setup:', err);
    }
  }, []);

  useEffect(() => {
    if (!voiceEnabled || !audio?.url) return;
    console.log('[Chatstream] Audio URL received:', audio);
    
    try { window.speechSynthesis?.cancel(); } catch {}
    const isAbsolute = /^https?:\/\//i.test(audio.url);
    const rawUrl = isAbsolute ? audio.url : `${apiHttpBase}${audio.url}`;
    console.log('[Chatstream] Raw audio URL:', rawUrl);
    lastAudioUrlRef.current = rawUrl;
    
    (async () => {
      try {
        // revoke previous
        try { if (currentBlobUrlRef.current) { URL.revokeObjectURL(currentBlobUrlRef.current); currentBlobUrlRef.current = ""; } } catch {}
        // Use raw URL with Unity bridge; blob fallback retained but not primary
        let urlForIframe = rawUrl;
        try {
          const resp = await fetch(rawUrl, { credentials: "include" });
          const blob = await resp.blob();
          const blobUrl = URL.createObjectURL(blob);
          currentBlobUrlRef.current = blobUrl;
          // Keep blob as secondary option if raw URL fails
        } catch (err) {
          console.warn('[Chatstream] Failed to fetch audio blob:', err);
        }
        
        const sendToIframe = () => {
          const iframe = (avatarRef.current && avatarRef.current.querySelector("iframe")) || document.getElementById("avatar-preload-iframe");
          console.log('[Chatstream] Sending audio to iframe:', iframe);
          const targetWin = iframe?.contentWindow;
          if (targetWin) {
            try { 
              targetWin.postMessage({ type: "unlock_audio" }, "*" ); 
              console.log('[Chatstream] Sent unlock_audio to iframe');
            } catch (err) {
              console.warn('[Chatstream] Failed to send unlock_audio:', err);
            }
            try { 
              targetWin.postMessage({ type: "tts_stop" }, "*" ); 
              console.log('[Chatstream] Sent tts_stop to iframe');
            } catch (err) {
              console.warn('[Chatstream] Failed to send tts_stop:', err);
            }
            // Fix: Ensure the URL is properly formatted and sent
            try {
              targetWin.postMessage({ type: "tts_play", url: urlForIframe }, "*" );
              console.log('[Chatstream] Sent TTS URL to iframe:', urlForIframe);
              return true;
            } catch (err) {
              console.error('[Chatstream] Failed to send tts_play:', err);
              return false;
            }
          } else {
            console.warn('[Chatstream] Avatar iframe not found');
            return false;
          }
        };
        
        let tries = 0;
        if (!sendToIframe()) {
          console.log('[Chatstream] Retrying to send audio to iframe...');
          const id = setInterval(() => {
            tries += 1;
            console.log(`[Chatstream] Retry attempt ${tries}`);
            if (sendToIframe() || tries >= 12) {
              clearInterval(id);
              if (tries >= 12) {
                console.error('[Chatstream] Failed to send audio to iframe after 12 attempts');
              }
            }
          }, 300);
        }
      } catch (err) {
        console.error('[Chatstream] Error sending audio to iframe:', err);
      }
    })();
    
    try {
      const el = htmlAudioRef.current;
      if (el) { el.pause?.(); el.currentTime = 0; el.src = ""; }
    } catch {}
  }, [audio, voiceEnabled, apiHttpBase]);

  const send = (preText) => {
    const text = (preText ?? input).trim();
    if (!text) return;
    // Proactively unlock avatar audio
    try {
      const iframe = (avatarRef.current && avatarRef.current.querySelector("iframe")) || document.getElementById("avatar-preload-iframe");
      const targetWin = iframe?.contentWindow;
      if (targetWin) {
        targetWin.postMessage({ type: "unlock_audio" }, "*");
      }
    } catch {}
    sendUserText(text);
    setInput("");
  };

  const quick = (intent, extra = "") => {
    const map = {
      simplify: "Explain the above in simpler words with a short example.",
      examples: "Give 3 progressively harder examples with solutions.",
      quiz: "Create a 5-question practice quiz and then show answers.",
      summary: "Summarize key points in bullets and 1 analogy.",
    };
    send(map[intent] + (extra ? `\n${extra}` : ""));
  };

  // Notes helpers
  const addNote = () => {
    const v = noteDraft.trim(); if (!v) return;
    const next = [{ id: Date.now(), text: v }, ...notes];
    setNotes(next);
    setNoteDraft("");
    try { localStorage.setItem("tutor_notes", JSON.stringify(next)); } catch {}
  };
  const removeNote = (id) => {
    const next = notes.filter(n => n.id !== id);
    setNotes(next);
    try { localStorage.setItem("tutor_notes", JSON.stringify(next)); } catch {}
  };
  const togglePlan = (idx) => {
    const next = plan.map((p,i)=> i===idx ? { ...p, d: !p.d } : p);
    setPlan(next);
    try { localStorage.setItem("tutor_plan", JSON.stringify(next)); } catch {}
  };

  // Auto-scroll chat to latest message
  useEffect(() => {
    const el = logRef.current; if (!el) return;
    el.scrollTop = el.scrollHeight;
  }, [messages]);

  return (
    <div className="app-shell">
      <div className="chat-grid">
        {/* Left half: Avatar */}
        <div className="card" style={{ padding:0, overflow:"hidden" }}>
          <div className="avatar-banner" id="avatar-container" ref={avatarRef}></div>
        </div>

        {/* Right half: Chat */}
        <div className="card chat-surface">
          <div style={{ display:"flex", alignItems:"center", justifyContent:"space-between" }}>
            <div className={`ws-pill ${connected ? "ok" : "bad"}`}>{connected ? "WS connected" : "WS disconnected"}</div>
            <label className="helper" style={{ display:"flex", alignItems:"center", gap:8 }}>
              <input
                type="checkbox"
                checked={voiceEnabled}
                onChange={(e) => { try { window.speechSynthesis?.cancel(); } catch {} ; return setVoiceEnabled(e.target.checked); }}
              />
              Server voice {audio?.provider ? `(provider: ${audio.provider})` : null}
            </label>
          </div>

          <div className="chat-log" ref={logRef}>
            {messages.map((m, i) => {
              if (m.role === "user") {
                return (
                  <div key={i} className="msg msg-user">
                    <div className="bubble user">{m.content}</div>
                    <div className="avatar user">U</div>
                  </div>
                );
              }

              if (m.role === "assistant_stream") {
                return (
                  <div key={i} className="msg">
                    <div className="avatar ai">AI</div>
                    <div className="bubble assistant">{(m.content || "").replaceAll("❓", "").replaceAll("❔", "").trim()}</div>
                  </div>
                );
              }

              if (m.role === "assistant") {
                return (
                  <div key={i} className="msg">
                    <div className="avatar ai">AI</div>
                    <div className="bubble assistant"><AssistantMessage data={m.content} /></div>
                  </div>
                );
              }

              if (m.role === "system") {
                return (
                  <div key={i} className="msg" style={{ justifyContent:"center" }}>
                    <div className="bubble" style={{ opacity:.85 }}>{m.content}</div>
                  </div>
                );
              }

              return null;
            })}
            {/* typing indicator when last message is streaming */}
            {messages.length > 0 && messages[messages.length - 1]?.role === "assistant_stream" && (
              <div className="typing"><span>AI is typing</span><div className="dot" /><div className="dot" /><div className="dot" /></div>
            )}
          </div>

          {/* quick suggestion chips */}
          <div className="chips">
            {["Explain in simpler words","Give examples","Summarize","Create a practice quiz"].map((c,i) => (
              <button key={i} className="chip" onClick={() => send(c)}>{c}</button>
            ))}
          </div>

          <div className="composer" style={{ marginTop: 12, gap: 10 }}>
            <input
              className="input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Type your message…"
              onKeyDown={(e) => e.key === "Enter" && send()}
            />
            <button className="btn primary" onClick={() => send()} aria-label="Send message">
              <span className="icon" aria-hidden>
                <svg viewBox="0 0 24 24"><path d="M2.01 21 23 12 2.01 3 2 10l15 2-15 2z"/></svg>
              </span>
            </button>
            <div className="mic-wrap">
              <MicToSTTButton
                endpoint={sttEndpoint}
                onResult={(text) => send(text)}
                size={48}
              />
            </div>
          </div>

          <div className="helper" style={{ marginTop: 6 }}>STT → {sttEndpoint}</div>
          {/* Hidden audio element disabled to force iframe-only */}
          <audio ref={htmlAudioRef} style={{ display:"none" }} preload="none" />
        </div>

        {/* Removed right utility column to keep a clean two-pane layout */}
      </div>
    </div>
  );
}

/** Renders both legacy string answers and new structured JSON */
function AssistantMessage({ data }) {
  const obj = typeof data === "string" ? { mode: "answer", summary: data } : data;
  return (
    <div>
      {obj.summary && <p style={{ marginTop: 0 }}><strong>{obj.summary}</strong></p>}
      {Array.isArray(obj.sections) && obj.sections.length > 0 && (
        <div style={{ marginTop: 8 }}>
          {obj.sections.map((s, i) => (
            <section key={i} style={{ marginBottom: 8 }}>
              {s.title && <h4 style={{ margin: "4px 0" }}>{s.title}</h4>}
              {Array.isArray(s.bullets) && s.bullets.length > 0 && (
                <ul style={{ margin: "4px 0 0 18px" }}>
                  {s.bullets.map((b, j) => <li key={j}>{b}</li>)}
                </ul>
              )}
              {s.body_md && <div style={{ marginTop: 4 }}>{s.body_md}</div>}
            </section>
          ))}
        </div>
      )}
      {Array.isArray(obj.steps) && obj.steps.length > 0 && (
        <div style={{ marginTop: 8 }}>
          <h4 style={{ margin: "4px 0" }}>Steps</h4>
          <ol style={{ margin: "4px 0 0 18px" }}>
            {obj.steps.map((st, i) => <li key={i}>{st}</li>)}
          </ol>
        </div>
      )}
      {Array.isArray(obj.examples) && obj.examples.length > 0 && (
        <div style={{ marginTop: 8 }}>
          <h4 style={{ margin: "4px 0" }}>Examples</h4>
          <ul style={{ margin: "4px 0 0 18px" }}>
            {obj.examples.map((ex, i) => <li key={i}><code>{ex}</code></li>)}
          </ul>
        </div>
      )}
      {obj.mode === "ask" && Array.isArray(obj.clarifying_questions) && obj.clarifying_questions.length > 0 && (
        <div style={{ marginTop: 8 }}>
          <h4 style={{ margin: "4px 0" }}>Before I answer…</h4>
          <ul style={{ margin: "4px 0 0 18px" }}>
            {obj.clarifying_questions.map((q, i) => <li key={i}>{q}</li>)}
          </ul>
          <div style={{ fontSize: 12, color: "#666", marginTop: 4 }}>
            Reply to any of the questions above, then press Send.
          </div>
        </div>
      )}
    </div>
  );
}

/**
 * MIC → WAV (client-side) → POST /agent/stt
 * Uses an AudioWorklet (best), falls back to ScriptProcessor if needed.
 */
function MicToSTTButton({ endpoint, onResult, size = 48 }) {
  const [listening, setListening] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [hint, setHint] = useState("");
  const canvasRef = useRef(null);
  const [stream, setStream] = useState(null);
  const [audioCtx, setAudioCtx] = useState(null);
  const [analyser, setAnalyser] = useState(null);
  const chunksRef = useRef([]);         // Float32 chunks (mono)
  const workletNodeRef = useRef(null);
  const scriptNodeRef = useRef(null);

  // Draw simple waveform
  const draw = () => {
    if (!analyser) return;
    const canvas = canvasRef.current; if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const data = new Uint8Array(analyser.frequencyBinCount);
    (function loop() {
      if (!analyser) return;
      requestAnimationFrame(loop);
      analyser.getByteTimeDomainData(data);
      ctx.clearRect(0,0,canvas.width,canvas.height);
      ctx.beginPath();
      const slice = canvas.width / data.length; let x = 0;
      for (let i=0;i<data.length;i++){ const v=data[i]/128.0; const y=(v*canvas.height)/2; i?ctx.lineTo(x,y):ctx.moveTo(x,y); x+=slice; }
      ctx.stroke();
    })();
  };

  async function start() {
    if (listening || uploading) return;
    setHint("Requesting mic…");
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: true });
      setStream(s);

      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const src = ctx.createMediaStreamSource(s);
      const an = ctx.createAnalyser(); an.fftSize = 1024;
      src.connect(an);
      setAudioCtx(ctx); setAnalyser(an);
      draw();

      chunksRef.current = [];

      // Prefer AudioWorklet
      try {
        const workletJs = `
          class PCMWorklet extends AudioWorkletProcessor {
            process(inputs) {
              const ch0 = inputs[0][0];
              if (ch0) {
                const buf = new Float32Array(ch0.length);
                buf.set(ch0);
                this.port.postMessage(buf, [buf.buffer]);
              }
              return true;
            }
          }
          registerProcessor('pcm-worklet', PCMWorklet);
        `;
        const blobURL = URL.createObjectURL(new Blob([workletJs], { type: "application/javascript" }));
        await ctx.audioWorklet.addModule(blobURL);
        URL.revokeObjectURL(blobURL);

        const node = new AudioWorkletNode(ctx, "pcm-worklet");
        src.connect(node);
        node.port.onmessage = (e) => { chunksRef.current.push(e.data); };
        workletNodeRef.current = node;
      } catch {
        // Fallback: ScriptProcessor (older browsers)
        const sp = ctx.createScriptProcessor(4096, 1, 1);
        sp.onaudioprocess = (ev) => {
          const ch0 = ev.inputBuffer.getChannelData(0);
          const buf = new Float32Array(ch0.length);
          buf.set(ch0);
          chunksRef.current.push(buf);
        };
        src.connect(sp); sp.connect(ctx.destination);
        scriptNodeRef.current = sp;
      }

      setListening(true);
      setHint("Listening…");
    } catch (e) {
      console.warn(e);
      setHint("Mic blocked / not available");
    }
  }

  function stop() {
    try { workletNodeRef.current?.disconnect(); } catch {}
    try { scriptNodeRef.current?.disconnect(); } catch {}
    try { stream?.getTracks().forEach(t => t.stop()); } catch {}
    try { audioCtx?.close(); } catch {}
    setListening(false);
    setStream(null); setAudioCtx(null); setAnalyser(null);
  }

  // Downsample Float32 mono to 16k with linear interpolation
  function downsampleTo16k(float32, inRate) {
    const outRate = 16000;
    if (inRate === outRate) return float32;
    const ratio = inRate / outRate;
    const outLen = Math.round(float32.length / ratio);
    const out = new Float32Array(outLen);
    let pos = 0;
    for (let i = 0; i < outLen; i++) {
      const idx = i * ratio;
      const i0 = Math.floor(idx);
      const i1 = Math.min(i0 + 1, float32.length - 1);
      const frac = idx - i0;
      out[i] = float32[i0] * (1 - frac) + float32[i1] * frac;
      pos += ratio;
    }
    return out;
  }

  // Float32 [-1,1] → 16-bit PCM
  function floatTo16BitPCM(float32) {
    const out = new DataView(new ArrayBuffer(float32.length * 2));
    let offset = 0;
    for (let i = 0; i < float32.length; i++, offset += 2) {
      let s = Math.max(-1, Math.min(1, float32[i]));
      s = s < 0 ? s * 0x8000 : s * 0x7FFF;
      out.setInt16(offset, s, true);
    }
    return out.buffer;
  }

  // Build WAV header + data for mono 16-bit @16k
  function encodeWAV(samples16, sampleRate = 16000) {
    const numChannels = 1, bytesPerSample = 2;
    const blockAlign = numChannels * bytesPerSample;
    const byteRate = sampleRate * blockAlign;
    const dataSize = samples16.byteLength;

    const buffer = new ArrayBuffer(44 + dataSize);
    const view = new DataView(buffer);

    function writeStr(view, offset, str) {
      for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
    }

    writeStr(view, 0,  "RIFF");
    view.setUint32(4,  36 + dataSize, true);
    writeStr(view, 8,  "WAVE");
    writeStr(view, 12, "fmt ");
    view.setUint32(16, 16, true);         // PCM chunk length
    view.setUint16(20, 1, true);          // PCM format
    view.setUint16(22, numChannels, true);
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, byteRate, true);
    view.setUint16(32, blockAlign, true);
    view.setUint16(34, bytesPerSample * 8, true);
    writeStr(view, 36, "data");
    view.setUint32(40, dataSize, true);

    // copy PCM data after header
    new Uint8Array(buffer, 44).set(new Uint8Array(samples16));
    return buffer;
  }

  async function uploadWav() {
    try {
      setUploading(true);
      setHint("Transcribing…");

      // concat Float32 chunks
      const sr = audioCtx?.sampleRate || 48000;
      const total = chunksRef.current.reduce((n, c) => n + c.length, 0);
      const mono = new Float32Array(total);
      let off = 0;
      for (const c of chunksRef.current) { mono.set(c, off); off += c.length; }

      // resample → 16k, encode to 16-bit PCM WAV
      const ds = downsampleTo16k(mono, sr);
      const pcm16 = floatTo16BitPCM(ds);
      const wav = encodeWAV(pcm16, 16000);

      const blob = new Blob([wav], { type: "audio/wav" });
      const form = new FormData();
      form.append("audio", blob, "speech.wav");
      form.append("lang", "auto");

      const res = await fetch(endpoint, {
        method: "POST",
        body: form,
        credentials: "include", // send cookies if your auth uses them
      });
      const json = await res.json().catch(() => ({}));
      console.log("STT JSON →", json);
      const text = (json?.text || "").trim();
      if (text) onResult?.(text);
      else setHint(json?.error || "No speech detected");
    } catch (e) {
      console.warn(e);
      setHint("Upload/Transcribe failed");
    } finally {
      setUploading(false);
    }
  }

  const toggle = async () => {
    if (listening) {
      stop();
      await uploadWav();
    } else {
      await start();
    }
  };

  useEffect(() => {
    return () => { try { stop(); } catch {} };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div style={{ display:"flex", alignItems:"center", gap:12 }}>
      <button
        onClick={toggle}
        disabled={uploading}
        title={listening ? "Stop" : "Speak"}
        style={{
          width:size, height:size, borderRadius:16, border:"none",
          cursor: uploading ? "wait" : "pointer",
          background: listening
            ? "radial-gradient(120px 120px at center, rgba(255,0,120,.35), rgba(255,0,120,.15) 60%, rgba(0,0,0,0) 61%), linear-gradient(135deg,#111,#333)"
            : "linear-gradient(135deg,#111,#333)",
          boxShadow: listening
            ? "0 0 0 6px rgba(255,0,120,.15), 0 10px 24px rgba(0,0,0,.35)"
            : "0 10px 24px rgba(0,0,0,.35)",
          color:"#fff", fontSize:18, fontWeight:700, display:"flex", alignItems:"center", justifyContent:"center"
        }}
      >
        {uploading ? (
          <svg viewBox="0 0 50 50" width="22" height="22" style={{ fill:"none", stroke:"#fff", strokeWidth:4 }}>
            <circle cx="25" cy="25" r="20" style={{ opacity:.3 }} />
            <path d="M25 5 a20 20 0 0 1 0 40" style={{ strokeDasharray: 80, strokeDashoffset: 40 }} />
          </svg>
        ) : listening ? (
          <svg viewBox="0 0 24 24" width="20" height="20" fill="#fff"><rect x="6" y="6" width="12" height="12" rx="2" /></svg>
        ) : (
          <svg viewBox="0 0 24 24" width="20" height="20" fill="#fff"><path d="M12 14a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v5a3 3 0 0 0 3 3zm-7-3h2a7 7 0 0 0 14 0h2a9 9 0 0 1-18 0zm7 8h4v2H8v-2h4z"/></svg>
        )}
      </button>
      <div style={{ flex:1 }}>
        <canvas ref={canvasRef} width={220} height={36} style={{ width:220, height:36, borderRadius:10 }} />
        <div style={{ fontSize:12, color:"#aaa", marginTop:4, minHeight:16 }}>
          {uploading ? "Transcribing…" : hint}
        </div>
      </div>
    </div>
  );
}
