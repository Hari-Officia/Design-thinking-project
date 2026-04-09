// frontend/src/components/RatingWidget.jsx
import React, { useState } from "react";
const API = "http://localhost:8000";

export default function RatingWidget({ token, onClose }) {
  const [stars,   setStars]   = useState(0);
  const [hover,   setHover]   = useState(0);
  const [comment, setComment] = useState("");
  const [done,    setDone]    = useState(false);
  const [loading, setLoading] = useState(false);

  const LABELS = ["","Very Poor","Poor","Decent","Accurate","Very Accurate!"];

  async function submit() {
    if (!stars) return;
    setLoading(true);
    await fetch(`${API}/api/rating`, {
      method:"POST",
      headers:{"Content-Type":"application/json","Authorization":`Bearer ${token}`},
      body:JSON.stringify({rating:stars,comment}),
    });
    setLoading(false); setDone(true);
    setTimeout(onClose, 2200);
  }

  return (
    <div style={{ position:"fixed", inset:0, background:"rgba(0,0,0,0.75)",
      display:"flex", alignItems:"center", justifyContent:"center", zIndex:2000, backdropFilter:"blur(6px)" }}>
      <div style={{ background:"#08111f", border:"1px solid #1e3a5f", borderRadius:16,
        padding:32, width:370, boxShadow:"0 0 80px #4a9eff22", animation:"fadeUp .3s ease" }}>
        {done ? (
          <div style={{ textAlign:"center", padding:"10px 0" }}>
            <div style={{ fontSize:52, marginBottom:12, filter:"drop-shadow(0 0 20px #f5a623)" }}>⭐</div>
            <div style={{ fontSize:16, color:"#00e5a0", fontFamily:"monospace", fontWeight:700 }}>Thanks for your feedback!</div>
          </div>
        ) : (
          <>
            <div style={{ display:"flex", justifyContent:"space-between", alignItems:"center", marginBottom:20 }}>
              <div>
                <div style={{ fontFamily:"'Outfit',sans-serif", fontWeight:800, fontSize:16, color:"#e8f2ff" }}>Rate Our Accuracy</div>
                <div style={{ fontSize:9, color:"#2a4a6e", fontFamily:"monospace", letterSpacing:2, marginTop:3 }}>HOW ACCURATE ARE THE AI MODELS?</div>
              </div>
              <button onClick={onClose} style={{ background:"none", border:"none", color:"#3d5580", cursor:"pointer", fontSize:22 }}>×</button>
            </div>

            <div style={{ display:"flex", justifyContent:"center", gap:8, marginBottom:10 }}>
              {[1,2,3,4,5].map(s=>(
                <button key={s} onMouseEnter={()=>setHover(s)} onMouseLeave={()=>setHover(0)}
                  onClick={()=>setStars(s)} style={{
                    background:"none", border:"none", cursor:"pointer", fontSize:38,
                    transition:"transform .15s", transform:(hover||stars)>=s?"scale(1.25)":"scale(1)",
                    filter:(hover||stars)>=s?"drop-shadow(0 0 10px #f5a623)":"grayscale(1) opacity(.3)",
                  }}>⭐</button>
              ))}
            </div>

            {(hover||stars) > 0 && (
              <div style={{ textAlign:"center", fontSize:12, color:"#f5a623", fontFamily:"monospace", marginBottom:14 }}>
                {LABELS[hover||stars]}
              </div>
            )}

            <textarea value={comment} onChange={e=>setComment(e.target.value)}
              placeholder="What could be improved? (optional)" rows={3}
              style={{ width:"100%", background:"#0a1525", border:"1px solid #0d1e35", borderRadius:8,
                padding:"10px 12px", color:"#c5d4e8", fontSize:12, fontFamily:"monospace",
                outline:"none", resize:"none", marginBottom:16, boxSizing:"border-box" }}/>

            <button onClick={submit} disabled={!stars||loading} style={{
              width:"100%", background:stars?"linear-gradient(135deg,#f5a62320,#f5a62310)":"#08111f",
              border:`1px solid ${stars?"#f5a62355":"#1e3050"}`, color:stars?"#f5a623":"#2a4a6e",
              borderRadius:10, padding:"12px 0", cursor:stars?"pointer":"not-allowed",
              fontSize:12, fontFamily:"monospace", fontWeight:700,
            }}>{loading?"Submitting…":"⭐  SUBMIT RATING"}</button>
          </>
        )}
      </div>
    </div>
  );
}
