// frontend/src/App.jsx
import React, { useState, useEffect } from "react";
import LoginPage     from "./pages/LoginPage";
import ScraperPage   from "./pages/ScraperPage";
import WorkspacesPage from "./pages/WorkspacesPage";
import Analyzer      from "./components/Analyzer";
import { TrustRing, ScoreBar } from "./components/TrustScore";
import RatingWidget   from "./components/RatingWidget";
import ExtensionPage from "./pages/ExtensionPage";
import { BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid,
         PieChart, Pie, Cell, ResponsiveContainer } from "recharts";

const API = "http://localhost:8000";

const TABS = [
  { id:"analyzer",   icon:"🔍", label:"Analyzer"   },
  { id:"scraper",    icon:"🕷",  label:"URL Scraper" },
  { id:"workspaces", icon:"📁", label:"Workspaces"  },
  { id:"dashboard",  icon:"📊", label:"Dashboard"   },
  { id:"extension",  icon:"🧩", label:"Extension"   },
];

/* ── Mini Dashboard ─────────────────────────────────────────────── */
function Dashboard({ token }) {
  const [stats,   setStats]   = useState(null);
  const [queue,   setQueue]   = useState([]);
  const [loading, setLoading] = useState(true);
  const H = { Authorization:`Bearer ${token}` };

  useEffect(()=>{
    Promise.all([
      fetch(`${API}/api/stats`,{headers:H}).then(r=>r.json()),
      fetch(`${API}/api/moderation/queue`,{headers:H}).then(r=>r.json()),
    ]).then(([s,q])=>{ setStats(s); setQueue(Array.isArray(q)?q:[]); setLoading(false); });
  },[]);

  if (loading) return <div style={{ color:"#2a4a6e", fontFamily:"monospace", padding:40 }}>Loading…</div>;

  const barData = stats ? [
    { name:"Fake",    v:stats.fake_detected,     fill:"#ff4d6d" },
    { name:"Abusive", v:stats.abuse_detected,    fill:"#f97316" },
    { name:"AI Img",  v:stats.ai_image_detected, fill:"#a78bfa" },
    { name:"Clean",   v:Math.max(0,stats.total_analyzed-stats.fake_detected-stats.abuse_detected), fill:"#00e5a0" },
  ] : [];
  const pieData = stats ? [
    { name:"Pending",  value:stats.pending,  color:"#f5a623" },
    { name:"Approved", value:stats.approved, color:"#00e5a0" },
    { name:"Rejected", value:stats.rejected, color:"#ff4d6d" },
    { name:"Escalated",value:stats.escalated,color:"#a78bfa" },
  ].filter(d=>d.value>0) : [];

  async function act(id, action) {
    await fetch(`${API}/api/moderation/action`,{method:"POST",headers:{...H,"Content-Type":"application/json"},
      body:JSON.stringify({review_id:id,action})});
    setQueue(q=>q.map(item=>item.review_id===id?{...item,status:action}:item));
  }

  return (
    <div>
      {stats && (
        <div style={{ display:"flex", gap:12, marginBottom:22, flexWrap:"wrap" }}>
          {[["Total",stats.total_analyzed,"#4a9eff"],["Pending",stats.pending,"#f5a623"],
            ["Approved",stats.approved,"#00e5a0"],["Rejected",stats.rejected,"#ff4d6d"],
            ["Avg Trust",stats.avg_trust_score,"#a78bfa"],["Saved",stats.saved_results||0,"#4a9eff"]].map(([l,v,c])=>(
            <div key={l} style={{ background:"#08111f", border:`1px solid ${c}22`, borderRadius:11,
              padding:"14px 18px", flex:1, minWidth:90 }}>
              <div style={{ fontSize:24, fontWeight:800, color:c, fontFamily:"'Outfit',sans-serif" }}>{v}</div>
              <div style={{ fontSize:9, color:"#2a4a6e", fontFamily:"monospace", marginTop:2 }}>{l}</div>
            </div>
          ))}
        </div>
      )}

      {stats && stats.total_analyzed > 0 && (
        <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:16, marginBottom:22 }}>
          <div style={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:12, padding:20 }}>
            <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:14, fontFamily:"monospace" }}>DETECTION BREAKDOWN</div>
            <ResponsiveContainer width="100%" height={160}>
              <BarChart data={barData} barSize={34}>
                <CartesianGrid strokeDasharray="3 3" stroke="#0d1e35"/>
                <XAxis dataKey="name" stroke="#2a4a6e" fontSize={10}/>
                <YAxis stroke="#2a4a6e" fontSize={10}/>
                <Tooltip contentStyle={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:8, fontFamily:"monospace" }}/>
                <Bar dataKey="v">{barData.map((d,i)=><Cell key={i} fill={d.fill}/>)}</Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div style={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:12, padding:20 }}>
            <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:14, fontFamily:"monospace" }}>MODERATION STATUS</div>
            <ResponsiveContainer width="100%" height={160}>
              <PieChart>
                <Pie data={pieData} dataKey="value" cx="50%" cy="50%" outerRadius={60}
                  label={({name,value})=>`${name} ${value}`} labelLine={{stroke:"#1e3050"}}>
                  {pieData.map((d,i)=><Cell key={i} fill={d.color}/>)}
                </Pie>
                <Tooltip contentStyle={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:8 }}/>
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Moderation queue */}
      <div style={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:12, overflow:"hidden" }}>
        <div style={{ padding:"13px 18px", borderBottom:"1px solid #0d1e35",
          fontSize:10, color:"#4a9eff", letterSpacing:2, fontFamily:"monospace" }}>
          MODERATION QUEUE ({queue.filter(q=>q.status==="pending").length} pending)
        </div>
        {queue.length===0 ? (
          <div style={{ padding:30, textAlign:"center", color:"#1e3050", fontSize:12, fontFamily:"monospace" }}>
            No items yet. Analyze some reviews first.
          </div>
        ) : queue.slice(0,20).map(item=>{
          const tc = item.trust?.score>=70?"#00e5a0":item.trust?.score>=40?"#f5a623":"#ff4d6d";
          return (
            <div key={item.review_id} style={{ padding:"12px 18px", borderBottom:"1px solid #080f1e",
              display:"flex", alignItems:"center", gap:12 }}>
              <div style={{ width:34, height:34, borderRadius:"50%", background:tc+"1a",
                border:`2px solid ${tc}44`, display:"flex", alignItems:"center", justifyContent:"center",
                fontSize:11, fontWeight:800, color:tc, fontFamily:"monospace", flexShrink:0 }}>
                {Math.round(item.trust?.score||0)}
              </div>
              <div style={{ flex:1, minWidth:0 }}>
                <div style={{ fontSize:12, color:"#c5d4e8", fontFamily:"monospace",
                  overflow:"hidden", textOverflow:"ellipsis", whiteSpace:"nowrap", marginBottom:2 }}>
                  {item.text||item.review_id}
                </div>
                <div style={{ fontSize:9, color:"#3d5580", fontFamily:"monospace" }}>
                  {item.source} · {item.fake_review?.is_fake?"⚠ FAKE ":""}
                  {item.abuse?.is_abusive?`🚫 ${item.abuse.severity} `:""}
                </div>
              </div>
              <span style={{ fontSize:9, color:{pending:"#f5a623",approved:"#00e5a0",rejected:"#ff4d6d",escalated:"#a78bfa"}[item.status]||"#4a6a8a",
                fontFamily:"monospace", letterSpacing:1, marginRight:8 }}>{item.status?.toUpperCase()}</span>
              {item.status==="pending" && (
                <div style={{ display:"flex", gap:5 }}>
                  <button onClick={()=>act(item.review_id,"approved")} style={{
                    background:"#00e5a018", border:"1px solid #00e5a044", color:"#00e5a0",
                    borderRadius:6, padding:"4px 9px", cursor:"pointer", fontSize:10, fontFamily:"monospace" }}>✓</button>
                  <button onClick={()=>act(item.review_id,"rejected")} style={{
                    background:"#ff4d6d18", border:"1px solid #ff4d6d44", color:"#ff4d6d",
                    borderRadius:6, padding:"4px 9px", cursor:"pointer", fontSize:10, fontFamily:"monospace" }}>✗</button>
                  <button onClick={()=>act(item.review_id,"escalated")} style={{
                    background:"#a78bfa18", border:"1px solid #a78bfa44", color:"#a78bfa",
                    borderRadius:6, padding:"4px 9px", cursor:"pointer", fontSize:10, fontFamily:"monospace" }}>↑</button>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

/* ── App Shell ──────────────────────────────────────────────────── */
export default function App() {
  const [auth,       setAuth]       = useState(()=>{ try{return JSON.parse(localStorage.getItem("ti_auth")||"null");}catch{return null;} });
  const [tab,        setTab]        = useState("analyzer");
  const [workspaces, setWorkspaces] = useState([]);
  const [showRating, setShowRating] = useState(false);

  // Fetch workspaces once logged in
  useEffect(()=>{
    if (!auth?.token) return;
    fetch(`http://localhost:8000/api/workspaces`,{headers:{Authorization:`Bearer ${auth.token}`}})
      .then(r=>r.json()).then(d=>setWorkspaces(Array.isArray(d)?d:[])).catch(()=>{});
  },[auth]);

  function handleLogin(data) {
    localStorage.setItem("ti_auth", JSON.stringify(data));
    setAuth(data);
    // Show rating prompt after 30s of first login
    setTimeout(()=>setShowRating(true), 30000);
  }

  function logout() {
    localStorage.removeItem("ti_auth");
    setAuth(null); setWorkspaces([]);
  }

  if (!auth) return <LoginPage onLogin={handleLogin}/>;

  return (
    <>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Outfit:wght@600;800;900&display=swap');
        * { box-sizing:border-box; margin:0; padding:0; }
        body { background:#03050d; }
        @keyframes fadeUp { from{opacity:0;transform:translateY(14px)} to{opacity:1;transform:translateY(0)} }
        @keyframes pulse { 0%,100%{opacity:1}50%{opacity:.35} }
        button:focus,input:focus,select:focus,textarea:focus { outline:none; }
        ::-webkit-scrollbar { width:4px; }
        ::-webkit-scrollbar-thumb { background:#1e3050; border-radius:2px; }
        select option { background:#0a1525; color:#c5d4e8; }
      `}</style>

      <div style={{ minHeight:"100vh", background:"#03050d", color:"#c5d4e8", fontFamily:"'Space Mono',monospace" }}>
        {/* ── Header ─────────────────────────────────── */}
        <div style={{ background:"#06090f", borderBottom:"1px solid #0d1e35",
          padding:"14px 36px", display:"flex", alignItems:"center", justifyContent:"space-between",
          position:"sticky", top:0, zIndex:100 }}>
          <div style={{ display:"flex", alignItems:"center", gap:12 }}>
            <div style={{ fontSize:26, filter:"drop-shadow(0 0 12px #4a9eff66)" }}>🛡️</div>
            <div>
              <div style={{ fontFamily:"'Outfit',sans-serif", fontWeight:900, fontSize:18, color:"#e8f4ff", letterSpacing:-.5 }}>
                Trust Integrity
              </div>
              <div style={{ fontSize:8, color:"#1e3050", letterSpacing:3, fontFamily:"monospace" }}>REVIEW PLATFORM v3</div>
            </div>
          </div>

          {/* Tabs */}
          <div style={{ display:"flex", gap:3, background:"#08111f", border:"1px solid #0d1e35", borderRadius:10, padding:3 }}>
            {TABS.map(t=>(
              <button key={t.id} onClick={()=>setTab(t.id)} style={{
                background:tab===t.id?"#0f1f38":"transparent",
                border:`1px solid ${tab===t.id?"#1e3a5f":"transparent"}`,
                color:tab===t.id?"#4a9eff":"#2a4a6e", borderRadius:7,
                padding:"7px 16px", cursor:"pointer", fontSize:11,
                fontFamily:"monospace", fontWeight:700, display:"flex", alignItems:"center",
                gap:5, transition:"all .2s",
              }}><span>{t.icon}</span>{t.label}</button>
            ))}
          </div>

          {/* Right actions */}
          <div style={{ display:"flex", alignItems:"center", gap:10 }}>
            {/* Platform badges */}
            <div style={{ display:"flex", gap:6 }}>
              {[["▶","#ff0000"],["◉","#4285f4"],["Ƶ","#e23744"],["⊛","#fc8019"]].map(([ic,c])=>(
                <span key={ic} style={{ fontSize:13, color:c, fontFamily:"monospace",
                  filter:`drop-shadow(0 0 5px ${c}66)` }}>{ic}</span>
              ))}
            </div>
            {/* Pulse dot */}
            <div style={{ width:7, height:7, borderRadius:"50%", background:"#00e5a0",
              animation:"pulse 2s infinite", marginLeft:4 }}/>
            {/* Rate button */}
            <button onClick={()=>setShowRating(true)} style={{
              background:"#f5a62318", border:"1px solid #f5a62344", color:"#f5a623",
              borderRadius:7, padding:"5px 12px", cursor:"pointer", fontSize:11, fontFamily:"monospace",
            }}>⭐ Rate</button>
            {/* User + logout */}
            <div style={{ fontSize:11, color:"#3d5580", fontFamily:"monospace" }}>👤 {auth.name}</div>
            <button onClick={logout} style={{
              background:"transparent", border:"1px solid #1e3050", color:"#4a6a8a",
              borderRadius:7, padding:"5px 12px", cursor:"pointer", fontSize:10, fontFamily:"monospace",
            }}>Sign out</button>
          </div>
        </div>

        {/* ── Content ─────────────────────────────────── */}
        <div style={{ maxWidth:1160, margin:"0 auto", padding:"30px 36px" }}>
          <div style={{ animation:"fadeUp .3s ease" }} key={tab}>
            {tab==="analyzer"   && <Analyzer      token={auth.token} workspaces={workspaces}/>}
            {tab==="scraper"    && <ScraperPage   token={auth.token} workspaces={workspaces}/>}
            {tab==="workspaces" && <WorkspacesPage token={auth.token} onWorkspacesChange={setWorkspaces}/>}
            {tab==="dashboard"  && <Dashboard     token={auth.token}/> }
            {tab==="extension"  && <ExtensionPage />}
          </div>
        </div>
      </div>

      {showRating && <RatingWidget token={auth.token} onClose={()=>setShowRating(false)}/>}
    </>
  );
}
