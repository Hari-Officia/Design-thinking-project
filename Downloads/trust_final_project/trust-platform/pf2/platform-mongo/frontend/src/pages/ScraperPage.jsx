// frontend/src/pages/ScraperPage.jsx
// UPDATED: Copy-paste detection, abusive highlighting, image authenticity display
import React, { useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid,
         PieChart, Pie, Cell, ResponsiveContainer } from "recharts";

const API = "http://localhost:8000";
const PC  = { YouTube:"#ff0000", "Google Maps":"#4285f4", Zomato:"#e23744", Swiggy:"#fc8019" };
const PI  = { YouTube:"▶", "Google Maps":"◉", Zomato:"Ƶ", Swiggy:"⊛" };

function Bar2({ val, color, label }) {
  return (
    <div style={{ marginBottom: 7 }}>
      <div style={{ display:"flex", justifyContent:"space-between", fontSize:10,
        color:"#4a6a8a", marginBottom:3, fontFamily:"monospace" }}>
        <span>{label}</span>
        <span style={{ color }}>{Math.round(val * 100)}%</span>
      </div>
      <div style={{ height:4, background:"#080f1e", borderRadius:2 }}>
        <div style={{ width:`${val*100}%`, height:"100%", background:color,
          borderRadius:2, transition:"width 1s ease" }}/>
      </div>
    </div>
  );
}

// ── Abusive Comment Highlighter ───────────────────────────────────────────────
// Highlights toxic keywords in review text with a red tint
const ABUSE_WORDS = [
  "idiot","stupid","useless","terrible","worst","horrible","awful","disgusting",
  "pathetic","rude","fraud","scam","liar","cheat","worst","trash","garbage",
  "moron","hate","disgusting","dumb","incompetent","crap",
];

function HighlightedText({ text, isAbusive, severity }) {
  if (!isAbusive) {
    return <span style={{ fontSize:12, color:"#c5d4e8", fontFamily:"monospace",
      lineHeight:1.6 }}>{text}</span>;
  }
  // Split text and highlight abusive words
  const regex = new RegExp(`\\b(${ABUSE_WORDS.join("|")})\\b`, "gi");
  const parts  = text.split(regex);
  const color  = severity === "severe" ? "#ff1744" : severity === "moderate" ? "#ff6b35" : "#ffaa00";
  const bgCol  = severity === "severe" ? "#ff174422" : severity === "moderate" ? "#ff6b3522" : "#ffaa0022";

  return (
    <span style={{ fontSize:12, color:"#c5d4e8", fontFamily:"monospace", lineHeight:1.6 }}>
      {parts.map((part, i) =>
        regex.test(part) ? (
          <mark key={i} style={{
            background: bgCol,
            color: color,
            borderRadius: 3,
            padding: "0 3px",
            fontWeight: 700,
            border: `1px solid ${color}44`,
          }}>{part}</mark>
        ) : part
      )}
    </span>
  );
}

// ── Copy-Paste Badge ──────────────────────────────────────────────────────────
function CopyPasteBadge({ copyPaste, dupCount }) {
  if (!copyPaste) return null;
  return (
    <span style={{
      fontSize:9, color:"#f59e0b", fontFamily:"monospace",
      background:"#f59e0b18", border:"1px solid #f59e0b44",
      borderRadius:6, padding:"2px 8px", display:"inline-flex", alignItems:"center", gap:4,
    }}>
      ♻ COPY-PASTE {dupCount > 1 ? `(${dupCount}×)` : ""}
    </span>
  );
}

// ── Image Authenticity Badge ──────────────────────────────────────────────────
function ImageBadge({ imageUrl }) {
  if (!imageUrl) return null;
  return (
    <a href={imageUrl} target="_blank" rel="noopener noreferrer" style={{
      fontSize:9, color:"#a78bfa", fontFamily:"monospace",
      background:"#a78bfa18", border:"1px solid #a78bfa44",
      borderRadius:6, padding:"2px 8px", display:"inline-flex", alignItems:"center", gap:4,
      textDecoration:"none",
    }}>
      🖼 VIEW IMAGE
    </a>
  );
}

export default function ScraperPage({ token, workspaces = [] }) {
  const [url,      setUrl]      = useState("");
  const [wsId,     setWsId]     = useState("");
  const [maxN,     setMaxN]     = useState(10);
  const [loading,  setLoading]  = useState(false);
  const [result,   setResult]   = useState(null);
  const [err,      setErr]      = useState(null);
  const [expanded, setExpanded] = useState(null);
  const [filter,   setFilter]   = useState("all"); // all | fake | abusive | copy_paste | clean

  const DEMOS = [
    ["▶  YouTube",  "#ff0000", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"],
    ["◉  GMaps",    "#4285f4", "https://maps.google.com/maps/place/Kitchen+65"],
    ["Ƶ  Zomato",   "#e23744", "https://www.zomato.com/chennai/some-restaurant-123"],
    ["⊛  Swiggy",   "#fc8019", "https://www.swiggy.com/restaurants/some-restaurant-456"],
  ];

  async function run() {
    if (!url.trim()) return;
    setLoading(true); setErr(null); setResult(null);
    setExpanded(null); setFilter("all");
    try {
      const r = await fetch(`${API}/api/scrape`, {
        method:"POST",
        headers:{"Content-Type":"application/json","Authorization":`Bearer ${token}`},
        body: JSON.stringify({ url, workspace_id: wsId||null, max_items: maxN }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail||"Scrape failed");
      setResult(d);
    } catch(e) { setErr(e.message); }
    finally { setLoading(false); }
  }

  const pCol = result ? (PC[result.platform] || "#4a9eff") : "#4a9eff";

  const chartData = result ? [
    { name:"Fake",       v: result.summary.fake||0,       fill:"#ff4d6d" },
    { name:"Abusive",    v: result.summary.abusive||0,    fill:"#f97316" },
    { name:"Copy-Paste", v: result.summary.copy_paste||0, fill:"#f59e0b" },
    { name:"Clean",      v: result.summary.clean||0,      fill:"#00e5a0" },
  ] : [];

  // Filtered items
  const filteredItems = result ? result.items.filter(item => {
    if (filter === "all")        return true;
    if (filter === "fake")       return item.analysis?.fake_review?.is_fake;
    if (filter === "abusive")    return item.analysis?.abuse?.is_abusive;
    if (filter === "copy_paste") return item.copy_paste;
    if (filter === "clean")      return !item.analysis?.fake_review?.is_fake &&
                                        !item.analysis?.abuse?.is_abusive &&
                                        !item.copy_paste;
    return true;
  }) : [];

  return (
    <div>
      {/* ── Input panel ─────────────────────────────────── */}
      <div style={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:14,
        padding:24, marginBottom:20 }}>
        <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:3, marginBottom:14,
          fontFamily:"monospace" }}>
          PASTE A LINK — WE SCRAPE & ANALYZE ALL REVIEWS AUTOMATICALLY
        </div>

        {/* Demo URL buttons */}
        <div style={{ display:"flex", gap:8, marginBottom:14, flexWrap:"wrap" }}>
          {DEMOS.map(([lbl, c, durl]) => (
            <button key={lbl} onClick={() => setUrl(durl)} style={{
              background:c+"18", border:`1px solid ${c}33`, color:c, borderRadius:7,
              padding:"6px 14px", cursor:"pointer", fontSize:11, fontFamily:"monospace",
            }}>{lbl}</button>
          ))}
        </div>

        <input value={url} onChange={e=>setUrl(e.target.value)}
          placeholder="Paste YouTube / Google Maps / Zomato / Swiggy URL here…"
          style={{ width:"100%", background:"rgba(8,16,34,.9)", border:"1px solid #1e3a5f",
            borderRadius:9, padding:"12px 14px", color:"#c8dff5", fontSize:13,
            fontFamily:"monospace", outline:"none", marginBottom:14, boxSizing:"border-box" }}
          onFocus={e=>e.target.style.borderColor="#4a9eff"}
          onBlur={e=>e.target.style.borderColor="#1e3a5f"}/>

        <div style={{ display:"flex", gap:12, marginBottom:16 }}>
          <div style={{ flex:1 }}>
            <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:6,
              fontFamily:"monospace" }}>SAVE TO WORKSPACE</div>
            <select value={wsId} onChange={e=>setWsId(e.target.value)} style={{
              width:"100%", background:"#0a1525", border:"1px solid #0d1e35", borderRadius:8,
              padding:"9px 12px", color:"#c8dff5", fontSize:12, fontFamily:"monospace", outline:"none",
            }}>
              <option value="">— Don't save —</option>
              {workspaces.map(w=><option key={w.id} value={w.id}>{w.name}</option>)}
            </select>
          </div>
          <div style={{ flex:"0 0 110px" }}>
            <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:6,
              fontFamily:"monospace" }}>MAX ITEMS (up to 500)</div>
            <input type="number" min="5" max="500" value={maxN}
              onChange={e=>setMaxN(+e.target.value)}
              style={{ width:"100%", background:"#0a1525", border:"1px solid #0d1e35", borderRadius:8,
                padding:"9px 12px", color:"#c8dff5", fontSize:13, fontFamily:"monospace", outline:"none" }}/>
          </div>
        </div>

        <button onClick={run} disabled={loading||!url.trim()} style={{
          width:"100%", background:`linear-gradient(135deg,${pCol}20,${pCol}0d)`,
          border:`1px solid ${pCol}44`, color:loading?"#2a4a6e":pCol,
          borderRadius:10, padding:"14px 0", cursor:loading?"not-allowed":"pointer",
          fontSize:12, fontFamily:"monospace", fontWeight:700, letterSpacing:1, transition:"all .2s",
        }}>{loading?"⟳  SCRAPING & ANALYZING ALL REVIEWS…":"▶  SCRAPE & ANALYZE"}</button>

        {err && <div style={{ marginTop:12, padding:12, background:"#1a0812",
          border:"1px solid #ff4d6d33", borderRadius:8, color:"#ff4d6d",
          fontSize:12, fontFamily:"monospace" }}>⚠  {err}</div>}
      </div>

      {/* ── Results ──────────────────────────────────────── */}
      {result && (
        <>
          {/* Summary cards */}
          <div style={{ display:"flex", gap:12, marginBottom:18, flexWrap:"wrap" }}>
            <div style={{ background:"#08111f", border:`1px solid ${pCol}33`, borderRadius:12,
              padding:"16px 20px", display:"flex", alignItems:"center", gap:12, flex:2, minWidth:200 }}>
              <div style={{ fontSize:28, color:pCol, fontFamily:"monospace", fontWeight:900,
                filter:`drop-shadow(0 0 10px ${pCol}88)` }}>
                {PI[result.platform]||"🔗"}
              </div>
              <div>
                <div style={{ fontSize:17, fontWeight:800, color:pCol,
                  fontFamily:"'Outfit',sans-serif" }}>{result.platform}</div>
                <div style={{ fontSize:11, color:"#3d5580", fontFamily:"monospace" }}>
                  {result.total} reviews analyzed
                </div>
              </div>
            </div>
            {[
              ["Fake",       result.summary.fake,       "#ff4d6d", "fake"],
              ["Abusive",    result.summary.abusive,    "#f97316", "abusive"],
              ["Copy-Paste", result.summary.copy_paste, "#f59e0b", "copy_paste"],
              ["Clean",      result.summary.clean,      "#00e5a0", "clean"],
              ["Avg Trust",  result.summary.avg_trust,  "#4a9eff", null],
            ].map(([l,v,c,f])=>(
              <div key={l}
                onClick={()=>f && setFilter(filter===f?"all":f)}
                style={{ background:"#08111f", border:`1px solid ${f&&filter===f?c:c+"22"}`,
                  borderRadius:12, padding:"16px 20px", flex:1, minWidth:90,
                  cursor:f?"pointer":"default",
                  boxShadow: f&&filter===f ? `0 0 12px ${c}44` : "none",
                  transition:"all .2s" }}>
                <div style={{ fontSize:24, fontWeight:800, color:c,
                  fontFamily:"'Outfit',sans-serif" }}>{v}</div>
                <div style={{ fontSize:9, color:"#3d5580", fontFamily:"monospace", marginTop:2 }}>
                  {l} {f ? (filter===f?"▲ (active)":"click to filter") : ""}
                </div>
              </div>
            ))}
          </div>

          {/* Charts */}
          <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:16, marginBottom:20 }}>
            <div style={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:12, padding:20 }}>
              <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:14,
                fontFamily:"monospace" }}>DETECTION BREAKDOWN</div>
              <ResponsiveContainer width="100%" height={160}>
                <BarChart data={chartData} barSize={32}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#0d1e35"/>
                  <XAxis dataKey="name" stroke="#2a4a6e" fontSize={9}/>
                  <YAxis stroke="#2a4a6e" fontSize={10}/>
                  <Tooltip contentStyle={{ background:"#08111f", border:"1px solid #0d1e35",
                    borderRadius:8, fontFamily:"monospace" }}/>
                  <Bar dataKey="v" name="Count">
                    {chartData.map((d,i)=><Cell key={i} fill={d.fill}/>)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div style={{ background:"#08111f", border:"1px solid #0d1e35", borderRadius:12, padding:20 }}>
              <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2, marginBottom:14,
                fontFamily:"monospace" }}>REVIEW COMPOSITION</div>
              <ResponsiveContainer width="100%" height={160}>
                <PieChart>
                  <Pie data={chartData} dataKey="v" cx="50%" cy="50%" outerRadius={60}
                    label={({name,v})=>v>0?`${name} ${v}`:""} labelLine={{stroke:"#1e3050"}}>
                    {chartData.map((d,i)=><Cell key={i} fill={d.fill}/>)}
                  </Pie>
                  <Tooltip contentStyle={{ background:"#08111f", border:"1px solid #0d1e35",
                    borderRadius:8 }}/>
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Bot / Fake Signals Panel */}
          {result.summary.bot_signals && Object.keys(result.summary.bot_signals).length > 0 && (
            <div style={{ background:"#08111f", border:"1px solid #ff4d6d22", borderRadius:12,
              padding:20, marginBottom:20 }}>
              <div style={{ fontSize:9, color:"#ff4d6d", letterSpacing:3, marginBottom:14,
                fontFamily:"monospace" }}>
                🤖 BOT / FAKE SIGNALS DETECTED ACROSS ALL REVIEWS
              </div>
              <div style={{ display:"flex", flexWrap:"wrap", gap:10 }}>
                {Object.entries(result.summary.bot_signals).sort((a,b)=>b[1]-a[1]).map(([sig,cnt])=>{
                  const labels = {
                    repeated_content:    "♻ Repeated Content",
                    exclamation_burst:   "❗ Exclamation Burst",
                    generic_praise:      "🗣 Generic Praise",
                    rating_mismatch:     "⚠ Rating Mismatch",
                    urgency_cta:         "📢 Urgency / CTA",
                    emoji_overload:      "😵 Emoji Overload",
                    impersonation_claim: "🎭 Impersonation Claim",
                    short_padded:        "📄 Short Padded",
                    repetitive_words:    "🔁 Repetitive Words",
                    sentiment_flip:      "🔄 Sentiment Flip",
                    suspicious_pattern:  "🔍 Suspicious Pattern",
                  };
                  return (
                    <div key={sig} style={{ background:"#ff4d6d12",
                      border:"1px solid #ff4d6d33", borderRadius:8, padding:"8px 14px",
                      display:"flex", alignItems:"center", gap:8 }}>
                      <span style={{ fontSize:12, color:"#ff4d6d", fontFamily:"monospace",
                        fontWeight:700 }}>
                        {labels[sig]||sig.replace(/_/g," ")}
                      </span>
                      <span style={{ fontSize:11, color:"#c5d4e8", fontFamily:"monospace",
                        background:"#ff4d6d22", borderRadius:12, padding:"1px 8px" }}>
                        {cnt}×
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Copy-Paste Panel */}
          {result.summary.copy_paste > 0 && (
            <div style={{ background:"#08111f", border:"1px solid #f59e0b33", borderRadius:12,
              padding:20, marginBottom:20 }}>
              <div style={{ fontSize:9, color:"#f59e0b", letterSpacing:3, marginBottom:8,
                fontFamily:"monospace" }}>
                ♻ COPY-PASTE / DUPLICATE COMMENTS DETECTED
              </div>
              <div style={{ fontSize:12, color:"#8a9bae", fontFamily:"monospace" }}>
                {result.summary.copy_paste} review{result.summary.copy_paste > 1 ? "s" : ""} contain
                identical or near-identical text — typical of bot farms or coordinated fake review campaigns.
                These are highlighted in amber in the list below.
              </div>
            </div>
          )}

          {/* Filter bar */}
          <div style={{ display:"flex", gap:8, marginBottom:14, alignItems:"center" }}>
            <span style={{ fontSize:9, color:"#2a4a6e", fontFamily:"monospace", letterSpacing:2 }}>
              FILTER:
            </span>
            {[
              ["ALL",        "all",        "#4a9eff"],
              ["FAKE",       "fake",       "#ff4d6d"],
              ["ABUSIVE",    "abusive",    "#f97316"],
              ["COPY-PASTE", "copy_paste", "#f59e0b"],
              ["CLEAN",      "clean",      "#00e5a0"],
            ].map(([lbl,f,c]) => (
              <button key={f} onClick={()=>setFilter(f)} style={{
                background: filter===f ? c+"33" : "transparent",
                border: `1px solid ${filter===f ? c : c+"44"}`,
                color: filter===f ? c : c+"88",
                borderRadius:7, padding:"4px 12px", cursor:"pointer",
                fontSize:10, fontFamily:"monospace", transition:"all .15s",
              }}>{lbl} ({
                f==="all"        ? result.items.length :
                f==="fake"       ? result.summary.fake :
                f==="abusive"    ? result.summary.abusive :
                f==="copy_paste" ? result.summary.copy_paste :
                result.summary.clean
              })</button>
            ))}
          </div>

          {/* Individual rows */}
          <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:3, marginBottom:12,
            fontFamily:"monospace" }}>
            INDIVIDUAL REVIEW RESULTS — CLICK TO EXPAND
          </div>

          {filteredItems.length === 0 && (
            <div style={{ padding:30, textAlign:"center", color:"#2a4a6e",
              fontFamily:"monospace", fontSize:12 }}>
              No items match this filter.
            </div>
          )}

          {filteredItems.map((item, idx) => {
            const a   = item.analysis;
            if (!a) return null;
            const tc  = a.trust.score>=70?"#00e5a0":a.trust.score>=40?"#f5a623":"#ff4d6d";
            const open = expanded===idx;

            // Row border color: abusive > copy-paste > fake > normal
            const rowBorder = a.abuse.is_abusive
              ? "#f97316"
              : item.copy_paste
              ? "#f59e0b"
              : a.fake_review.is_fake
              ? "#ff4d6d"
              : tc;

            // Abusive row gets a red-tinted background
            const rowBg = a.abuse.is_abusive ? "#1a0a00" : "#08111f";

            return (
              <div key={idx} style={{
                background: rowBg,
                border: `1px solid ${rowBorder}44`,
                borderRadius:12, marginBottom:9, overflow:"hidden",
                boxShadow: a.abuse.is_abusive ? `0 0 10px #f9731622` : "none",
              }}>
                {/* Row header */}
                <div onClick={()=>setExpanded(open?null:idx)}
                  style={{ padding:"13px 18px", cursor:"pointer",
                    display:"flex", alignItems:"flex-start", gap:12 }}>
                  {/* Trust score circle */}
                  <div style={{ width:38, height:38, borderRadius:"50%", background:tc+"1a",
                    border:`2px solid ${tc}44`, display:"flex", alignItems:"center",
                    justifyContent:"center", fontSize:12, fontWeight:800, color:tc,
                    fontFamily:"monospace", flexShrink:0 }}>{Math.round(a.trust.score)}</div>

                  <div style={{ flex:1, minWidth:0 }}>
                    {/* Author + text */}
                    <div style={{ marginBottom:5 }}>
                      {item.author && (
                        <span style={{ fontSize:11, color:"#4a9eff", fontFamily:"monospace",
                          marginRight:6 }}>@{item.author}</span>
                      )}
                      {/* Highlighted text for abusive, plain for others */}
                      <HighlightedText
                        text={item.text}
                        isAbusive={a.abuse.is_abusive}
                        severity={a.abuse.severity}
                      />
                    </div>

                    {/* Status badges */}
                    <div style={{ display:"flex", gap:6, flexWrap:"wrap", marginTop:4 }}>
                      {a.fake_review.is_fake && (
                        <span style={{ fontSize:9, color:"#ff4d6d", fontFamily:"monospace",
                          background:"#ff4d6d18", borderRadius:6, padding:"2px 8px" }}>
                          ⚠ FAKE
                        </span>
                      )}
                      {a.abuse.is_abusive && (
                        <span style={{ fontSize:9, color:"#f97316", fontFamily:"monospace",
                          background:"#f9731622", borderRadius:6, padding:"2px 8px",
                          fontWeight:700, border:"1px solid #f9731644" }}>
                          🚫 ABUSIVE · {a.abuse.severity.toUpperCase()}
                        </span>
                      )}
                      <CopyPasteBadge copyPaste={item.copy_paste} dupCount={item.dup_count}/>
                      <ImageBadge imageUrl={item.image_url}/>
                      {!a.fake_review.is_fake && !a.abuse.is_abusive && !item.copy_paste && (
                        <span style={{ fontSize:9, color:"#00e5a0", fontFamily:"monospace" }}>
                          ✓ GENUINE & CLEAN
                        </span>
                      )}
                    </div>
                  </div>
                  <span style={{ fontSize:9, color:"#2a4a6e", fontFamily:"monospace",
                    flexShrink:0 }}>{open?"▲":"▼"}</span>
                </div>

                {/* Expanded detail */}
                {open && (
                  <div style={{ borderTop:"1px solid #0d1e35", padding:"18px 18px",
                    background:"#050c1a" }}>
                    <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr",
                      gap:18, marginBottom:16 }}>
                      <div>
                        <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2,
                          marginBottom:10, fontFamily:"monospace" }}>SCORES</div>
                        <Bar2 val={a.fake_review.fake_score}  color="#ff4d6d" label="Fake Score"/>
                        <Bar2 val={a.fake_review.real_score}  color="#00e5a0" label="Genuine Score"/>
                        <Bar2 val={a.abuse.abuse_score}       color="#f97316" label="Abuse Score"/>
                        <Bar2 val={a.trust.score/100}         color={tc}      label="Trust Score"/>
                      </div>
                      <div>
                        <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2,
                          marginBottom:10, fontFamily:"monospace" }}>HATE CATEGORIES</div>
                        {Object.entries(a.abuse.categories).map(([k,v])=>(
                          <Bar2 key={k} val={v} color="#f97316"
                            label={k.replace(/_/g," ").toUpperCase()}/>
                        ))}
                      </div>
                    </div>

                    {/* Copy-paste detail */}
                    {item.copy_paste && (
                      <div style={{ background:"#f59e0b12", border:"1px solid #f59e0b33",
                        borderRadius:10, padding:14, marginBottom:14 }}>
                        <div style={{ fontSize:9, color:"#f59e0b", letterSpacing:2,
                          marginBottom:6, fontFamily:"monospace" }}>♻ COPY-PASTE DETECTION</div>
                        <div style={{ fontSize:12, color:"#a08040", fontFamily:"monospace" }}>
                          This review text appears {item.dup_count}× across the scraped data.
                          {item.dup_count > 2
                            ? " High probability of coordinated bot farm activity."
                            : " Possible near-duplicate or reposted review."}
                        </div>
                      </div>
                    )}

                    {/* Explanation */}
                    {a.explanation && (
                      <div style={{ background:"#08111f", border:`1px solid ${tc}22`,
                        borderRadius:10, padding:16 }}>
                        <div style={{ fontSize:9, color:"#2a4a6e", letterSpacing:2,
                          marginBottom:10, fontFamily:"monospace" }}>CONTEXTUAL EXPLANATION</div>
                        <div style={{ fontSize:13, color:tc, fontFamily:"monospace",
                          marginBottom:10, lineHeight:1.6, fontWeight:700 }}>
                          {a.explanation.summary}
                        </div>
                        <div style={{ fontSize:11, color:"#4a7aaa", fontFamily:"monospace",
                          lineHeight:1.65, marginBottom:7 }}>
                          📝 <b>Fake/Genuine:</b> {a.explanation.fake_reason}
                        </div>
                        <div style={{ fontSize:11, color:"#4a7aaa", fontFamily:"monospace",
                          lineHeight:1.65, marginBottom:10 }}>
                          🚫 <b>Hate/Abuse:</b> {a.explanation.abuse_reason}
                        </div>
                        <div style={{ fontSize:12, color:"#c5d4e8", fontFamily:"monospace",
                          lineHeight:1.6, borderTop:"1px solid #0d1e35", paddingTop:10 }}>
                          💡 <b>Recommendation:</b> {a.explanation.overall}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </>
      )}
    </div>
  );
}
