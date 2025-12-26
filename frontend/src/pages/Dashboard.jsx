import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import ClassSelect from "../components/ClassSelect";

const CLASS12_MAP = {
    "Mathematics": [
      "Algebra",
      "Geometry",
      "Trigonometry",
      "Calculus",
      "Probability",
      "Statistics"
    ],
    "Physics": [
      "Mechanics",
      "Optics",
      "Thermodynamics",
      "Electricity & Magnetism",
      "Waves & Oscillations",
      "Modern Physics"
    ],
    "Chemistry": [
      "Atomic Structure",
      "Chemical Bonding",
      "Organic Chemistry",
      "Inorganic Chemistry",
      "Physical Chemistry"
    ],
    "Biology": [
      "Cell Biology",
      "Genetics",
      "Human Physiology",
      "Plant Physiology",
      "Ecology",
      "Evolution"
    ],
    "English": [
      "Grammar",
      "Reading Comprehension",
      "Writing",
      "Literature"
    ],
    "Computer Science": [
      "Programming Basics",
      "Data Structures",
      "Algorithms",
      "Web Development",
      "Databases"
    ],
    "Social Studies": [
      "History",
      "Geography",
      "Civics",
      "Economics"
    ]
};

export default function Dashboard() {
    const nav = useNavigate();
    const [clazz, setClazz] = useState(() => localStorage.getItem("tutor_clazz") || "");
    const [subject, setSubject] = useState(() => localStorage.getItem("tutor_subject") || "");
    const [topic, setTopic] = useState(() => localStorage.getItem("tutor_topic") || "");
  
    const isClass12 = clazz === "Class 12";
    const subjects = useMemo(() => (isClass12 ? Object.keys(CLASS12_MAP) : []), [isClass12]);
    const topics = useMemo(() => (isClass12 && subject ? CLASS12_MAP[subject] || [] : []), [isClass12, subject]);

    useEffect(() => {
        // reset subject/topic when class changes to keep state consistent
        setSubject((prev) => (isClass12 ? prev : ""));
        setTopic((prev) => (isClass12 ? prev : ""));
      }, [isClass12]);
    
      useEffect(() => {
        // reset topic when subject changes
        setTopic("");
      }, [subject]);
    
      useEffect(() => {
        try {
          if (clazz) localStorage.setItem("tutor_clazz", clazz);
          if (subject) localStorage.setItem("tutor_subject", subject);
          if (topic) localStorage.setItem("tutor_topic", topic);
        } catch {}
      }, [clazz, subject, topic]);
    
      const onStart = (e) => {
        e.preventDefault();
        if (!clazz) return;
        // For Class 12 require dropdowns; for others allow free text inputs
        const valid = isClass12 ? (subject && topic) : (subject && topic);
        if (!valid) return;
        try { localStorage.removeItem("tutor_greeted"); } catch {}
        nav("/chat-stream");
      };
    
      return (
        <div className="app-shell" style={{ maxWidth: 640 }}>
          <div className="card" style={{ padding: 24 }}>
            <h2 style={{ marginTop: 0 }}>Choose your lesson</h2>
            <p className="helper">Pick your class, subject, and topic to begin.</p>
    
            <form onSubmit={onStart} style={{ marginTop: 12, display:"grid", gap:12 }}>
              <ClassSelect value={clazz} onChange={setClazz} />
    
              {isClass12 ? (
                <>
                  <label className="field">
                    <span>Subject</span>
                    <select className="input" value={subject} onChange={(e) => setSubject(e.target.value)} required>
                      <option value="" disabled>Select subject</option>
                      {subjects.map((s) => <option key={s} value={s}>{s}</option>)}
                    </select>
                  </label>
    
                  <label className="field">
                    <span>Topic</span>
                    <select className="input" value={topic} onChange={(e) => setTopic(e.target.value)} required disabled={!subject}>
                      <option value="" disabled>{subject ? "Select topic" : "Pick subject first"}</option>
                      {topics.map((t) => <option key={t} value={t}>{t}</option>)}
                    </select>
                  </label>
                </>
              ) : (
                <>
                  <div className="helper">Dropdowns are provided for Class 12. For other classes, type your subject and topic.</div>
                  <label className="field">
                    <span>Subject</span>
                    <input className="input" value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="e.g., Mathematics" required />
                  </label>
                  <label className="field">
                    <span>Topic</span>
                    <input className="input" value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="e.g., Calculus" required />
                  </label>
                </>
              )}
    
              <button className="btn primary" type="submit" disabled={!clazz || !subject || !topic}>Start session</button>
            </form>
          </div>
        </div>
      );
    }