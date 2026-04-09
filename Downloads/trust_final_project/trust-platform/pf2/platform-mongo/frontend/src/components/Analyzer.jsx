// frontend/src/components/Analyzer.jsx
import React, { useState } from "react";
import { TrustRing, ScoreBar } from "./TrustScore";

const API = "http://localhost:8000";
const PRESETS = [
  { l:"🚨 Obvious Fake",  c:"#ff4d6d", rating:5, t:"BEST PRODUCT EVER!!! Changed my life!! AMAZING!! 5 STARS!!! BUY NOW!!!!" },
  { l:"🚫 Toxic",         c:"#f97316", rating:1, t:"Absolute garbage made by idiots. I hate this. Worst company ever, burn them down." },
  { l:"🟡 Suspicious",    c:"#f5a623", rating:5, t:"Great product. Works as expected. Fast delivery. Would buy again. Happy customer. Five stars." },
  { l:"✅ Genuine",        c:"#00e5a0", rating:4, t:"Used this blender for 3 months. Motor handles frozen fruit well but struggled with hard ice. Worth the price." },
];

export default function Analyzer({ token, workspaces = [] }) {
  const [text,    setText]    = useState("");
  const [rating,  setRating]  = useState(3);
  const [imgUrl,  setImgUrl]  = useState("");
  const [wsId,    setWsId]    = useState("");
  const [result,  setResult]  = useState(null);
  const [loading, setLoading] = useState(false);
  const [err,     setErr]     = useState(null);

  async function run() {
    if (!text.trim()) return;
    setLoading(true); setErr(null); setResult(null);
    try {
      const url = wsId ? `${API}/api/analyze?workspace_id=${wsId}` : `${API}/api/analyze`;
      const r = await fetch(url, {
        method:"POST",
        headers:{"Content-Type":"application/json","Authorization":`Bearer ${token}`},
        body:JSON.stringify({text, rating, image_url:imgUrl||null}),
      });
      if (!r.ok) throw new Error(`Error ${r.status}`);
      setResult(await r.json());
    } catch(e) { setErr(e.message); }
    finally { setLoading(false); }
  }

  const tc = result ? (result.trust.score>=70?"#00e5a0":result.trust.score>=40?"#f5a623":"#ff4d6d") : "#4a9eff";

  return (
    <div style={{ display:"flex", gap:22 }}>
      <div style={{ flex:1 }}>
        <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:3, marginBottom:10, fontFamily:"monospace" }}>QUICK TEST PRESETS</div>
        <div style={{ display:"flex", gap:7, marginBottom:18, flexWrap:"wrap" }}>
          {PRESETS.map(p=>(
            <button key={p.l} onClick={()=>{setText(p.t);setRating(p.rating);setResult(null);}} style={{
              background:"#08111f", border:`1px solid ${p.c}44`, color:p.c, borderRadius:7,
              padding:"7px 14px", cursor:"pointer", fontSize:11, fontFamily:"monospace",
            }}>{p.l}</button>
          ))}
        </div>

        <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:3, marginBottom:7, fontFamily:"monospace" }}>REVIEW TEXT</div>
        <textarea value={text} onChange={e=>setText(e.target.value)} placeholder="Paste a review to analyze…" rows={6}
          style={{ width:"100%", background:"#08111f", border:"1px solid #0d1e35", borderRadius:10,
            padding:14, color:"#c5d4e8", fontSize:13, fontFamily:"monospace", resize:"vertical",
            lineHeight:1.7, outline:"none", boxSizing:"border-box" }}/>

        <div style={{ display:"flex", gap:12, marginTop:12 }}>
          <div style={{ flex:"0 0 100px" }}>
            <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:6, fontFamily:"monospace" }}>RATING</div>
            <input type="number" min="1" max="5" step=".5" value={rating} onChange={e=>setRating(+e.target.value)}
              style={{ width:"100%", background:"#08111f", border:"1px solid #0d1e35", borderRadius:8,
                padding:"9px 10px", color:"#c5d4e8", fontSize:13, fontFamily:"monospace", outline:"none" }}/>
          </div>
          <div style={{ flex:1 }}>
            <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:6, fontFamily:"monospace" }}>SAVE TO WORKSPACE</div>
            <select value={wsId} onChange={e=>setWsId(e.target.value)} style={{
              width:"100%", background:"#08111f", border:"1px solid #0d1e35", borderRadius:8,
              padding:"9px 12px", color:"#c5d4e8", fontSize:12, fontFamily:"monospace", outline:"none",
            }}>
              <option value="">— Don't save —</option>
              {workspaces.map(w=><option key={w.id} value={w.id}>{w.name}</option>)}
            </select>
          </div>
          <div style={{ flex:1 }}>
            <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:6, fontFamily:"monospace" }}>IMAGE URL (optional)</div>
            <input value={imgUrl} onChange={e=>setImgUrl(e.target.value)} placeholder="https://…"
              style={{ width:"100%", background:"#08111f", border:"1px solid #0d1e35", borderRadius:8,
                padding:"9px 10px", color:"#c5d4e8", fontSize:12, fontFamily:"monospace", outline:"none" }}/>
          </div>
        </div>

        <button onClick={run} disabled={loading||!text.trim()} style={{
          marginTop:14, width:"100%",
          background:loading?"#08111f":"linear-gradient(135deg,#0a2a50,#0d1e35)",
          border:`1px solid ${loading?"#0d1e35":"#1e3a5f"}`, color:loading?"#2a4a6e":"#4a9eff",
          borderRadius:10, padding:"14px 0", cursor:loading?"not-allowed":"pointer",
          fontSize:12, fontFamily:"monospace", fontWeight:700, letterSpacing:1, transition:"all .2s",
        }}>{loading?"⟳  RUNNING MODELS…":"▶  ANALYZE"}</button>

        {err && <div style={{ marginTop:12, padding:14, background:"#1a0812", border:"1px solid #ff4d6d33",
          borderRadius:8, fontSize:12, color:"#ff4d6d", fontFamily:"monospace" }}>⚠ {err}</div>}

        {result && !loading && (
          <div style={{ marginTop:18, animation:"fadeUp .4s ease" }}>
            {result.explanation && (
              <div style={{ background:"#060d1c", border:`1px solid ${tc}33`, borderRadius:12, padding:18, marginBottom:14 }}>
                <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:10, fontFamily:"monospace" }}>CONTEXTUAL EXPLANATION</div>
                <div style={{ fontSize:13, color:tc, fontFamily:"monospace", marginBottom:10, lineHeight:1.6, fontWeight:700 }}>{result.explanation.summary}</div>
                <div style={{ fontSize:11, color:"#4a7aaa", fontFamily:"monospace", lineHeight:1.65, marginBottom:7 }}>📝 <b>Fake/Genuine:</b> {result.explanation.fake_reason}</div>
                <div style={{ fontSize:11, color:"#4a7aaa", fontFamily:"monospace", lineHeight:1.65, marginBottom:9 }}>🚫 <b>Hate/Abuse:</b> {result.explanation.abuse_reason}</div>
                <div style={{ fontSize:12, color:"#c5d4e8", fontFamily:"monospace", lineHeight:1.6, borderTop:"1px solid #0d1e35", paddingTop:10 }}>💡 <b>Recommendation:</b> {result.explanation.overall}</div>
              </div>
            )}
            <Card title={result.fake_review.is_fake?"⚠ FAKE REVIEW":"✓ GENUINE REVIEW"} color={result.fake_review.is_fake?"#ff4d6d":"#00e5a0"}>
              <ScoreBar value={result.fake_review.fake_score} color="#ff4d6d" label="Fake Score"/>
              <ScoreBar value={result.fake_review.real_score} color="#00e5a0" label="Genuine Score"/>
            </Card>
            <Card title={result.abuse.is_abusive?`⚠ ABUSIVE — ${result.abuse.severity.toUpperCase()}`:"✓ CLEAN CONTENT"} color={result.abuse.is_abusive?"#f97316":"#00e5a0"}>
              <ScoreBar value={result.abuse.abuse_score} color="#f97316" label="Overall Abuse"/>
              <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, margin:"10px 0 8px", fontFamily:"monospace" }}>HATE CATEGORY BREAKDOWN</div>
              {Object.entries(result.abuse.categories).map(([k,v])=>(
                <ScoreBar key={k} value={v} color="#f97316" label={k.replace(/_/g," ").toUpperCase()}/>
              ))}
            </Card>
            {result.image && (
              <Card title={result.image.is_ai_generated?"🤖 AI-GENERATED IMAGE":"📷 REAL PHOTO"} color={result.image.is_ai_generated?"#a78bfa":"#00e5a0"}>
                <ScoreBar value={result.image.ai_score}   color="#a78bfa" label="AI Generated"/>
                <ScoreBar value={result.image.real_score} color="#00e5a0" label="Real Photo"/>
              </Card>
            )}
          </div>
        )}
      </div>

      <div style={{ width:230, flexShrink:0 }}>
        <div style={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:12, padding:22, textAlign:"center" }}>
          <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:3, marginBottom:16, fontFamily:"monospace" }}>TRUST SCORE</div>
          {result ? (<>
            <TrustRing score={result.trust.score}/>
            <div style={{ marginTop:14, padding:"10px 14px", background:"#0a1525", borderRadius:8, fontSize:13, fontWeight:700, color:tc }}>{result.trust.recommendation}</div>
            <div style={{ marginTop:14 }}>
              <ScoreBar value={result.trust.fake_risk/100}  color="#ff4d6d" label="Fake Risk"/>
              <ScoreBar value={result.trust.abuse_risk/100} color="#f97316" label="Abuse Risk"/>
              <ScoreBar value={result.trust.image_risk/100} color="#a78bfa" label="Image Risk"/>
            </div>
          </>) : <div style={{ color:"#1e3050", fontSize:11, padding:"28px 0", fontFamily:"monospace", lineHeight:1.8 }}>Run analysis<br/>to see score</div>}
        </div>
      </div>
    </div>
  );
}

function Card({ title, color, children }) {
  return (
    <div style={{ background:"#08111f", border:`1px solid ${color}22`, borderRadius:12, padding:18, marginBottom:14 }}>
      <div style={{ fontFamily:"'Outfit',sans-serif", fontWeight:800, fontSize:14, color, marginBottom:14 }}>{title}</div>
      {children}
    </div>
  );
}
