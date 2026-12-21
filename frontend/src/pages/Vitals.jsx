import { useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../services/api.js";
import { useAuth } from "../context/AuthContext.jsx";
import StatusBar from "../components/StatusBar.jsx";

const EMPTY = { age: "", systolic_bp: "", diastolic_bp: "", blood_sugar: "", body_temperature: "", heart_rate: "" };

const DEMO_FILL = {
  A: { age: 24, systolic_bp: 110, diastolic_bp: 70, blood_sugar: 5.4, body_temperature: 36.7, heart_rate: 78 },
  B: { age: 36, systolic_bp: 132, diastolic_bp: 86, blood_sugar: 8.2, body_temperature: 37.4, heart_rate: 98 },
  C: { age: 19, systolic_bp: 158, diastolic_bp: 102, blood_sugar: 12.4, body_temperature: 38.6, heart_rate: 124 },
};

export default function Vitals() {
  const { id } = useParams();
  const { user } = useAuth();
  const nav = useNavigate();
  const [vals, setVals] = useState(EMPTY);
  const [heard, setHeard] = useState("");
  const [extracted, setExtracted] = useState(null);
  const [err, setErr] = useState("");
  const [recState, setRecState] = useState("idle");
  const [spoken, setSpoken] = useState("Age 19, blood pressure 158 over 102, sugar 12.4, temperature 38.6, heart rate 124");
  const media = useRef(null);
  const chunks = useRef([]);
  const demo = sessionStorage.getItem("sahai.demoProfile") || "";

  function setField(k, v) {
    setVals((s) => ({ ...s, [k]: v }));
  }

  async function parseTranscript(text) {
    const r = await api("/api/voice/parse", {
      method: "POST",
      token: user.token,
      body: { encounter_id: id, transcript: text },
    });
    setExtracted(r);
    setHeard(r.heard);
    const next = { ...vals };
    for (const k of Object.keys(EMPTY)) {
      if (r[k] != null) next[k] = String(r[k]);
    }
    setVals(next);
  }

  async function startMic() {
    setErr("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      chunks.current = [];
      rec.ondataavailable = (e) => chunks.current.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunks.current, { type: rec.mimeType || "audio/webm" });
        const form = new FormData();
        form.append("encounter_id", id);
        form.append("transcript", spoken);
        form.append("audio", blob, "vitals.webm");
        try {
          const r = await api("/api/voice", { method: "POST", token: user.token, form });
          setExtracted(r);
          setHeard(r.heard);
          const next = { ...vals };
          for (const k of Object.keys(EMPTY)) if (r[k] != null) next[k] = String(r[k]);
          setVals(next);
        } catch (e) {
          setErr(e.message + " — you can still type or paste what you said.");
        }
        setRecState("idle");
      };
      media.current = rec;
      rec.start();
      setRecState("rec");
    } catch {
      setErr("Microphone unavailable. Type the vitals or paste a spoken sentence.");
    }
  }

  function stopMic() {
    media.current?.stop();
  }

  function confirmExtract() {
    setHeard("");
  }

  async function submit(source) {
    setErr("");
    try {
      const body = {
        encounter_id: id,
        age: Number(vals.age),
        systolic_bp: Number(vals.systolic_bp),
        diastolic_bp: Number(vals.diastolic_bp),
        blood_sugar: Number(vals.blood_sugar),
        body_temperature: Number(vals.body_temperature),
        heart_rate: Number(vals.heart_rate),
        source,
      };
      const result = await api("/api/vitals", { method: "POST", token: user.token, body });
      sessionStorage.setItem("sahai.lastScore", JSON.stringify(result));
      nav(`/encounter/${id}/result`);
    } catch (e) {
      setErr(e.message);
    }
  }

  return (
    <div className="app-shell">
      <StatusBar />
      <h2>Capture vitals</h2>
      <p className="lead">Speak first. Confirm what SahAI heard. Sensors are optional and never required.</p>
      {demo && (
        <button className="btn secondary" onClick={() => setVals(Object.fromEntries(Object.entries(DEMO_FILL[demo]).map(([k, v]) => [k, String(v)])))}>
          Fill Demo Mother {demo} sample vitals (simulated)
        </button>
      )}
      <div style={{ textAlign: "center" }}>
        <button className={`mic ${recState === "rec" ? "rec" : ""}`} type="button" onClick={recState === "rec" ? stopMic : startMic} aria-label="Record voice">
          {recState === "rec" ? "■" : "🎤"}
        </button>
        <p className="muted">{recState === "rec" ? "Recording — tap to stop" : "Tap microphone"}</p>
      </div>
      <label className="field">If Whisper is offline, type what you said</label>
      <textarea rows={3} value={spoken} onChange={(e) => setSpoken(e.target.value)} />
      <button className="btn secondary" type="button" onClick={() => parseTranscript(spoken).catch((e) => setErr(e.message))}>
        Transcribe / extract
      </button>
      {heard && (
        <div className="card">
          <p><strong>{heard}</strong></p>
          <p>Is this correct?</p>
          {extracted?.missing_fields?.length > 0 && (
            <p className="err">Still needed: {extracted.missing_fields.join(", ")}</p>
          )}
          <button className="btn primary" type="button" onClick={confirmExtract}>Confirm</button>
          <div style={{ height: 8 }} />
          <button className="btn secondary" type="button" onClick={() => setHeard("")}>Edit</button>
        </div>
      )}
      <div className="card">
        {[
          ["age", "Age (years)"],
          ["systolic_bp", "Systolic BP"],
          ["diastolic_bp", "Diastolic BP"],
          ["blood_sugar", "Blood sugar (mmol/L)"],
          ["body_temperature", "Temperature (°C)"],
          ["heart_rate", "Heart rate"],
        ].map(([k, label]) => (
          <div key={k}>
            <label className="field">{label}</label>
            <input inputMode="decimal" value={vals[k]} onChange={(e) => setField(k, e.target.value)} />
          </div>
        ))}
      </div>
      {err && <p className="err">{err}</p>}
      <button className="btn primary" onClick={() => submit(heard ? "voice" : "manual")}>Submit assessment</button>
      <p className="muted">Impossible values are rejected. Guided manual entry always works if a cuff or glucometer chip is unavailable.</p>
    </div>
  );
}
