// frontend/src/pages/WorkspacesPage.jsx
import React, { useState, useEffect } from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";

const API = "http://localhost:8000";

function TrustBadge({ score }) {
  const c = score>=70?"#00e5a0":score>=40?"#f5a623":"#ff4d6d";
  return (
    <span style={{ background:c+"18", color:c, border:`1px solid ${c}33`,
      borderRadius:20, padding:"2px 9px", fontSize:9, fontFamily:"monospace", whiteSpace:"nowrap" }}>
      {score>=70?"HIGH":score>=40?"MED":"LOW"} {Math.round(score)}
    </span>
  );
}

export default function WorkspacesPage({ token, onWorkspacesChange }) {
  const [list,     setList]     = useState([]);
  const [selected, setSelected] = useState(null);
  const [results,  setResults]  = useState([]);
  const [creating, setCreating] = useState(false);
  const [newName,  setNewName]  = useState("");
  const [newDesc,  setNewDesc]  = useState("");
  const [saving,   setSaving]   = useState(false);

  const H = { "Content-Type":"application/json", Authorization:`Bearer ${token}` };

  const fetchList = async () => {
    const r = await fetch(`${API}/api/workspaces`, { headers: H });
    const d = await r.json();
    setList(Array.isArray(d) ? d : []);
    onWorkspacesChange && onWorkspacesChange(Array.isArray(d) ? d : []);
  };

  const fetchResults = async (wsId) => {
    const r = await fetch(`${API}/api/workspaces/${wsId}/results`, { headers: H });
    const d = await r.json();
    setResults(Array.isArray(d) ? d : []);
  };

  useEffect(() => { fetchList(); }, []);

  const create = async () => {
    if (!newName.trim()) return;
    setSaving(true);
    await fetch(`${API}/api/workspaces`, { method:"POST", headers:H, body:JSON.stringify({name:newName,description:newDesc}) });
    setNewName(""); setNewDesc(""); setCreating(false); setSaving(false);
    fetchList();
  };

  const del = async (id) => {
    if (!window.confirm("Delete workspace and all saved results?")) return;
    await fetch(`${API}/api/workspaces/${id}`, { method:"DELETE", headers:H });
    if (selected?.id===id) { setSelected(null); setResults([]); }
    fetchList();
  };

  const select = (ws) => { setSelected(ws); fetchResults(ws.id); };

  // Stats from results
  const stats = results.length ? {
    avg:   Math.round(results.reduce((s,r)=>s+(r.trust?.score||0),0)/results.length),
    fake:  results.filter(r=>r.fake_review?.is_fake).length,
    abuse: results.filter(r=>r.abuse?.is_abusive).length,
    clean: results.filter(r=>!r.fake_review?.is_fake&&!r.abuse?.is_abusive).length,
  } : null;

  const trend = results.slice(-20).map((r,i)=>({
    n:`#${i+1}`, trust:Math.round(r.trust?.score||0),
    fake:Math.round((r.fake_review?.fake_score||0)*100),
    abuse:Math.round((r.abuse?.abuse_score||0)*100),
  }));

  return (
    <div style={{ display:"flex", gap:20, minHeight:400 }}>
      {/* ── Left sidebar ─────────────────────────────── */}
      <div style={{ width:250, flexShrink:0 }}>
        <div style={{ display:"flex", justifyContent:"space-between", alignItems:"center", marginBottom:14 }}>
          <div style={{ fontSize:10, color:"#4a9eff", letterSpacing:2, fontFamily:"monospace" }}>MY WORKSPACES</div>
          <button onClick={()=>setCreating(!creating)} style={{
            background:"#4a9eff18", border:"1px solid #4a9eff44", color:"#4a9eff",
            borderRadius:7, padding:"4px 12px", cursor:"pointer", fontSize:11, fontFamily:"monospace",
          }}>+ NEW</button>
        </div>

        {creating && (
          <div style={{ background:"#08111f", border:"1px solid #1e3a5f", borderRadius:10,
            padding:16, marginBottom:14, animation:"fadeUp .2s ease" }}>
            <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:7, fontFamily:"monospace" }}>WORKSPACE NAME</div>
            <input value={newName} onChange={e=>setNewName(e.target.value)}
              placeholder="e.g. My Restaurant, Product A"
              style={{ width:"100%", background:"#0a1525", border:"1px solid #0d1e35", borderRadius:7,
                padding:"8px 10px", color:"#c5d4e8", fontSize:12, fontFamily:"monospace",
                outline:"none", marginBottom:8, boxSizing:"border-box" }}/>
            <input value={newDesc} onChange={e=>setNewDesc(e.target.value)}
              placeholder="Description (optional)"
              style={{ width:"100%", background:"#0a1525", border:"1px solid #0d1e35", borderRadius:7,
                padding:"8px 10px", color:"#c5d4e8", fontSize:11, fontFamily:"monospace",
                outline:"none", marginBottom:12, boxSizing:"border-box" }}/>
            <div style={{ display:"flex", gap:8 }}>
              <button onClick={create} disabled={saving} style={{
                flex:1, background:"#00e5a018", border:"1px solid #00e5a044", color:"#00e5a0",
                borderRadius:7, padding:"8px 0", cursor:"pointer", fontSize:11, fontFamily:"monospace",
              }}>{saving?"…":"✓ Create"}</button>
              <button onClick={()=>setCreating(false)} style={{
                flex:1, background:"transparent", border:"1px solid #1e3050", color:"#4a6a8a",
                borderRadius:7, padding:"8px 0", cursor:"pointer", fontSize:11, fontFamily:"monospace",
              }}>Cancel</button>
            </div>
          </div>
        )}

        {list.length===0 ? (
          <div style={{ color:"#1e3050", fontSize:11, fontFamily:"monospace", padding:"20px 0", textAlign:"center", lineHeight:1.8 }}>
            No workspaces yet.<br/>Create one to track<br/>reviews per product.
          </div>
        ) : list.map(ws=>(
          <div key={ws.id} onClick={()=>select(ws)} style={{
            background:selected?.id===ws.id?"#0f1f38":"#08111f",
            border:`1px solid ${selected?.id===ws.id?"#1e3a5f":"#0d1e35"}`,
            borderRadius:10, padding:"13px 15px", marginBottom:8, cursor:"pointer", transition:"all .15s",
          }}>
            <div style={{ display:"flex", justifyContent:"space-between", alignItems:"flex-start" }}>
              <div style={{ flex:1, minWidth:0 }}>
                <div style={{ fontSize:13, color:"#c5d4e8", fontFamily:"monospace", fontWeight:700,
                  overflow:"hidden", textOverflow:"ellipsis", whiteSpace:"nowrap" }}>{ws.name}</div>
                {ws.description && <div style={{ fontSize:10, color:"#3d5580", fontFamily:"monospace", marginTop:2 }}>{ws.description}</div>}
                <div style={{ fontSize:9, color:"#2a4a6e", fontFamily:"monospace", marginTop:5 }}>
                  {ws.total||0} saved results
                </div>
              </div>
              <button onClick={e=>{e.stopPropagation();del(ws.id);}} style={{
                background:"none", border:"none", color:"#ff4d6d44", cursor:"pointer", fontSize:16, padding:"0 4px",
              }}>×</button>
            </div>
          </div>
        ))}
      </div>

      {/* ── Right panel ──────────────────────────────── */}
      <div style={{ flex:1 }}>
        {!selected ? (
          <div style={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:14,
            padding:60, textAlign:"center" }}>
            <div style={{ fontSize:48, marginBottom:12 }}>📁</div>
            <div style={{ fontSize:14, color:"#2a4a6e", fontFamily:"monospace" }}>Select a workspace</div>
            <div style={{ fontSize:11, color:"#1e3050", fontFamily:"monospace", marginTop:8, lineHeight:1.8 }}>
              Workspaces let you track reviews for specific<br/>products, shops, or channels separately.
            </div>
          </div>
        ) : (
          <>
            <div style={{ display:"flex", justifyContent:"space-between", alignItems:"center", marginBottom:20 }}>
              <div>
                <div style={{ fontFamily:"'Outfit',sans-serif", fontWeight:800, fontSize:20, color:"#e8f2ff" }}>{selected.name}</div>
                {selected.description && <div style={{ fontSize:11, color:"#3d5580", fontFamily:"monospace" }}>{selected.description}</div>}
              </div>
              <button onClick={()=>fetchResults(selected.id)} style={{
                background:"#0a1525", border:"1px solid #0d1e35", color:"#2a4a6e",
                borderRadius:7, padding:"6px 14px", cursor:"pointer", fontSize:11, fontFamily:"monospace",
              }}>↻ Refresh</button>
            </div>

            {/* Stat cards */}
            {stats && (
              <div style={{ display:"flex", gap:12, marginBottom:20, flexWrap:"wrap" }}>
                {[["Avg Trust",stats.avg,"#4a9eff"],["Fake",stats.fake,"#ff4d6d"],
                  ["Abusive",stats.abuse,"#f97316"],["Clean",stats.clean,"#00e5a0"]].map(([l,v,c])=>(
                  <div key={l} style={{ background:"#08111f", border:`1px solid ${c}22`, borderRadius:11,
                    padding:"14px 18px", flex:1, minWidth:80 }}>
                    <div style={{ fontSize:24, fontWeight:800, color:c, fontFamily:"'Outfit',sans-serif" }}>{v}</div>
                    <div style={{ fontSize:9, color:"#2a4a6e", fontFamily:"monospace", marginTop:2 }}>{l}</div>
                  </div>
                ))}
              </div>
            )}

            {/* Trend chart */}
            {trend.length > 1 && (
              <div style={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:12, padding:20, marginBottom:20 }}>
                <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:14, fontFamily:"monospace" }}>TRUST SCORE TREND (LAST 20)</div>
                <ResponsiveContainer width="100%" height={150}>
                  <LineChart data={trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#0d1e35"/>
                    <XAxis dataKey="n" stroke="#2a4a6e" fontSize={10}/>
                    <YAxis domain={[0,100]} stroke="#2a4a6e" fontSize={10}/>
                    <Tooltip contentStyle={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:8, fontFamily:"monospace" }}/>
                    <Line type="monotone" dataKey="trust" stroke="#4a9eff" strokeWidth={2} dot={{fill:"#4a9eff",r:2}} name="Trust"/>
                    <Line type="monotone" dataKey="fake"  stroke="#ff4d6d" strokeWidth={1} dot={false} name="Fake%"/>
                    <Line type="monotone" dataKey="abuse" stroke="#f97316" strokeWidth={1} dot={false} name="Abuse%"/>
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}

            {/* Results list */}
            {results.length===0 ? (
              <div style={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:12,
                padding:40, textAlign:"center", color:"#1e3050", fontSize:12, fontFamily:"monospace" }}>
                No saved results yet. Run Analyzer or Scraper and save to this workspace.
              </div>
            ) : [...results].reverse().map((r,i)=>{
              const tc = r.trust?.score>=70?"#00e5a0":r.trust?.score>=40?"#f5a623":"#ff4d6d";
              return (
                <div key={i} style={{ background:"#08111f", border:`1px solid ${tc}22`,
                  borderRadius:10, padding:"13px 17px", marginBottom:8 }}>
                  <div style={{ display:"flex", alignItems:"center", gap:12 }}>
                    <div style={{ flex:1, minWidth:0 }}>
                      <div style={{ fontSize:12, color:"#c5d4e8", fontFamily:"monospace",
                        overflow:"hidden", textOverflow:"ellipsis", whiteSpace:"nowrap", marginBottom:4 }}>
                        <span style={{ color:"#3d5580", marginRight:6 }}>[{r.source||"manual"}]</span>
                        {r.text||"No text"}
                      </div>
                      <div style={{ display:"flex", gap:8, alignItems:"center", flexWrap:"wrap" }}>
                        {r.fake_review?.is_fake  && <span style={{ fontSize:9, color:"#ff4d6d", fontFamily:"monospace" }}>⚠ FAKE</span>}
                        {r.abuse?.is_abusive      && <span style={{ fontSize:9, color:"#f97316", fontFamily:"monospace" }}>🚫 {r.abuse.severity?.toUpperCase()}</span>}
                        {!r.fake_review?.is_fake && !r.abuse?.is_abusive &&
                          <span style={{ fontSize:9, color:"#00e5a0", fontFamily:"monospace" }}>✓ CLEAN</span>}
                        <span style={{ fontSize:9, color:"#2a4a6e", fontFamily:"monospace" }}>{r.saved_at?.slice(0,10)}</span>
                      </div>
                    </div>
                    <TrustBadge score={r.trust?.score||0}/>
                  </div>
                  {r.explanation?.summary && (
                    <div style={{ marginTop:8, fontSize:11, color:"#4a6a8a", fontFamily:"monospace",
                      borderTop:"1px solid #0d1e35", paddingTop:8, lineHeight:1.5 }}>
                      {r.explanation.summary}
                    </div>
                  )}
                </div>
              );
            })}
          </>
        )}
      </div>
    </div>
  );
}
