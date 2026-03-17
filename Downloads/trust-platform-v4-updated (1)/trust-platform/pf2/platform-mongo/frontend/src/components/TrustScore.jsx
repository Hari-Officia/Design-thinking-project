// frontend/src/components/TrustScore.jsx
import React from "react";

export function TrustRing({ score }) {
  const p = Math.round(score);
  const c = p >= 70 ? "#00e5a0" : p >= 40 ? "#f5a623" : "#ff4d6d";
  const lv = p >= 70 ? "HIGH" : p >= 40 ? "MEDIUM" : "LOW";
  const r = 46, circ = 2 * Math.PI * r;
  return (
    <div style={{ textAlign: "center" }}>
      <svg width="120" height="120" viewBox="0 0 110 110">
        <circle cx="55" cy="55" r={r} fill="none" stroke="#111c2e" strokeWidth="9" />
        <circle cx="55" cy="55" r={r} fill="none" stroke={c} strokeWidth="9"
          strokeDasharray={`${(p/100)*circ} ${circ}`} strokeLinecap="round"
          transform="rotate(-90 55 55)"
          style={{ transition: "stroke-dasharray 1.2s ease, stroke 0.4s" }} />
        <text x="55" y="50" textAnchor="middle" fill={c} fontSize="22" fontWeight="800" fontFamily="monospace">{p}</text>
        <text x="55" y="64" textAnchor="middle" fill="#3d5580" fontSize="8" fontFamily="monospace">TRUST</text>
      </svg>
      <div style={{ fontSize: 10, fontWeight: 800, color: c, letterSpacing: 2, fontFamily:"monospace" }}>{lv}</div>
    </div>
  );
}

export function ScoreBar({ value, color, label }) {
  const p = Math.round(value * 100);
  return (
    <div style={{ marginBottom: 9 }}>
      <div style={{ display:"flex", justifyContent:"space-between", fontSize:11, color:"#6b7fa3", marginBottom:3, fontFamily:"monospace" }}>
        <span>{label}</span><span style={{ color }}>{p}%</span>
      </div>
      <div style={{ height:4, background:"#111c2e", borderRadius:2 }}>
        <div style={{ width:`${p}%`, height:"100%", background:color, borderRadius:2, transition:"width 1s ease" }} />
      </div>
    </div>
  );
}

export function Tag({ text, color }) {
  return (
    <span style={{ display:"inline-block", fontSize:10, padding:"2px 9px",
      background:color+"18", color, border:`1px solid ${color}44`,
      borderRadius:20, marginRight:5, marginBottom:5, fontFamily:"monospace" }}>{text}</span>
  );
}
