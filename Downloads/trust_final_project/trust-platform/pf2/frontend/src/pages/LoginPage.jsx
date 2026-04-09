// frontend/src/pages/LoginPage.jsx
import React, { useState, useEffect, useRef } from "react";

const API = "http://localhost:8000";

/* ─── Animated Galaxy Canvas ──────────────────────────────────── */
function Galaxy() {
  const ref = useRef();
  useEffect(() => {
    const cv = ref.current, ctx = cv.getContext("2d");
    let W = cv.width = window.innerWidth, H = cv.height = window.innerHeight, raf;
    const BRANDS = [
      { t: "▶", c: "#ff0000", label: "YouTube" },
      { t: "◉", c: "#4285f4", label: "GMaps"   },
      { t: "Ƶ", c: "#e23744", label: "Zomato"  },
      { t: "⊛", c: "#fc8019", label: "Swiggy"  },
    ];
    const stars = Array.from({ length: 220 }, (_, i) => ({
      x: Math.random() * W, y: Math.random() * H,
      vx: (Math.random() - .5) * .18, vy: (Math.random() - .5) * .18,
      brand: i < 80 ? BRANDS[i % 4] : null,
      r: i < 80 ? 7 + Math.random() * 5 : .8 + Math.random() * 1.8,
      a: .3 + Math.random() * .65, phase: Math.random() * Math.PI * 2,
      fs: i < 80 ? 11 + Math.random() * 6 : 0,
    }));
    function draw() {
      ctx.clearRect(0, 0, W, H);
      // background
      const bg = ctx.createRadialGradient(W*.5,H*.5,0,W*.5,H*.5,Math.max(W,H)*.7);
      bg.addColorStop(0,"#080c1a"); bg.addColorStop(.6,"#04060f"); bg.addColorStop(1,"#020408");
      ctx.fillStyle = bg; ctx.fillRect(0,0,W,H);
      // nebula clouds
      [[W*.15,H*.3,220,"#140a35"],[W*.8,H*.55,170,"#0a1535"],[W*.5,H*.1,130,"#0a2e20"]].forEach(([x,y,r,c])=>{
        const g=ctx.createRadialGradient(x,y,0,x,y,r); g.addColorStop(0,c+"99"); g.addColorStop(1,"transparent");
        ctx.fillStyle=g; ctx.beginPath(); ctx.arc(x,y,r,0,Math.PI*2); ctx.fill();
      });
      stars.forEach(s => {
        s.x+=s.vx; s.y+=s.vy; s.phase+=.018;
        if(s.x<0)s.x=W; if(s.x>W)s.x=0; if(s.y<0)s.y=H; if(s.y>H)s.y=0;
        const alpha = s.a*(.65+.35*Math.sin(s.phase));
        ctx.globalAlpha = alpha;
        if (s.brand) {
          const glow = ctx.createRadialGradient(s.x,s.y,0,s.x,s.y,s.r*3.5);
          glow.addColorStop(0, s.brand.c+"55"); glow.addColorStop(1,"transparent");
          ctx.fillStyle=glow; ctx.beginPath(); ctx.arc(s.x,s.y,s.r*3.5,0,Math.PI*2); ctx.fill();
          ctx.font=`bold ${s.fs}px monospace`; ctx.textAlign="center"; ctx.textBaseline="middle";
          ctx.fillStyle=s.brand.c; ctx.fillText(s.brand.t,s.x,s.y);
        } else {
          const hue=200+Math.sin(s.phase)*30;
          ctx.fillStyle=`hsl(${hue},55%,75%)`; ctx.beginPath(); ctx.arc(s.x,s.y,s.r,0,Math.PI*2); ctx.fill();
        }
        ctx.globalAlpha=1;
      });
      raf = requestAnimationFrame(draw);
    }
    draw();
    const onR=()=>{W=cv.width=window.innerWidth;H=cv.height=window.innerHeight;};
    window.addEventListener("resize",onR);
    return ()=>{cancelAnimationFrame(raf);window.removeEventListener("resize",onR);};
  },[]);
  return <canvas ref={ref} style={{position:"fixed",inset:0,zIndex:0}}/>;
}

/* ─── Reusable Input ───────────────────────────────────────────── */
function FInput({ label, type="text", value, onChange, placeholder }) {
  const [focus, setFocus] = useState(false);
  return (
    <div style={{marginBottom:15}}>
      <div style={{fontSize:9,color:"#3a6a9a",letterSpacing:3,marginBottom:6,fontFamily:"monospace"}}>{label}</div>
      <input type={type} value={value} onChange={e=>onChange(e.target.value)}
        placeholder={placeholder}
        onFocus={()=>setFocus(true)} onBlur={()=>setFocus(false)}
        style={{width:"100%",background:"rgba(8,16,35,0.85)",border:`1px solid ${focus?"#4a9eff":"#182840"}`,
          borderRadius:8,padding:"11px 14px",color:"#c8dff5",fontSize:13,fontFamily:"monospace",
          outline:"none",transition:"border .2s",boxSizing:"border-box"}}/>
    </div>
  );
}

function Btn({ children, onClick, loading, disabled, color="#4a9eff" }) {
  return (
    <button onClick={onClick} disabled={loading||disabled} style={{
      width:"100%",background:`linear-gradient(135deg,${color}20,${color}0d)`,
      border:`1px solid ${color}55`,color:loading||disabled?"#2a4a6e":color,
      borderRadius:10,padding:"12px 0",cursor:(loading||disabled)?"not-allowed":"pointer",
      fontSize:12,fontFamily:"monospace",fontWeight:700,letterSpacing:1,marginTop:8,transition:"all .2s",
    }}>{loading?"⟳  Please wait…":children}</button>
  );
}

function Msg({ text, ok }) {
  if(!text) return null;
  const c = ok ? "#00e5a0" : "#ff4d6d";
  return <div style={{padding:"9px 13px",background:c+"12",border:`1px solid ${c}33`,
    borderRadius:7,color:c,fontSize:11,fontFamily:"monospace",marginBottom:13,lineHeight:1.5}}>{text}</div>;
}

/* ─── Main LoginPage ───────────────────────────────────────────── */
export default function LoginPage({ onLogin }) {
  const [mode,  setMode]  = useState("login");
  const [email, setEmail] = useState("");
  const [pass,  setPass]  = useState("");
  const [name,  setName]  = useState("");
  const [otp,   setOtp]   = useState("");
  const [np,    setNp]    = useState("");
  const [load,  setLoad]  = useState(false);
  const [ok,    setOk]    = useState(null);
  const [err,   setErr]   = useState(null);

  const reset = () => { setOk(null); setErr(null); };
  const go = m => { setMode(m); reset(); };

  const post = async (path, body) => {
    const r = await fetch(`${API}${path}`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    return r.json();
  };

  async function doLogin() {
    if (!email||!pass) return setErr("Fill in all fields");
    setLoad(true); reset();
    const d = await post("/api/auth/login",{email,password:pass});
    setLoad(false);
    if (d.token) onLogin(d);
    else setErr(d.detail||d.error||"Login failed");
  }
  async function doRegister() {
    if (!email||!pass||!name) return setErr("Fill in all fields");
    setLoad(true); reset();
    const d = await post("/api/auth/register",{email,password:pass,name});
    setLoad(false);
    if (d.success) { setOk(d.message); go("login"); }
    else setErr(d.error||"Registration failed");
  }
  async function doSendOtp() {
    if (!email) return setErr("Enter your email first");
    setLoad(true); reset();
    const d = await post("/api/auth/otp/send",{email});
    setLoad(false);
    if (d.success) {
      const msg = d.otp_preview
        ? `OTP generated! (Email not configured — code: ${d.otp_preview})`
        : `✅ OTP sent to ${email}! Check your inbox.`;
      setOk(msg); go("otp");
    }
    else setErr(d.error);
  }
  async function doVerifyOtp() {
    if (!otp) return setErr("Enter the OTP");
    setLoad(true); reset();
    const d = await post("/api/auth/otp/verify",{email,otp});
    setLoad(false);
    if (d.success) { setOk("OTP verified! Set your new password."); go("reset"); }
    else setErr(d.error);
  }
  async function doReset() {
    if (!np) return setErr("Enter new password");
    setLoad(true); reset();
    const d = await post("/api/auth/reset-password",{email,new_password:np});
    setLoad(false);
    if (d.success) { setOk(d.message); go("login"); }
    else setErr(d.error);
  }

  return (
    <div style={{minHeight:"100vh",display:"flex",alignItems:"center",justifyContent:"center",position:"relative"}}>
      <Galaxy/>
      <div style={{position:"relative",zIndex:10,width:390}}>
        {/* Logo / header */}
        <div style={{textAlign:"center",marginBottom:28}}>
          <div style={{fontSize:44,filter:"drop-shadow(0 0 20px #4a9eff88)"}}>🛡️</div>
          <div style={{fontFamily:"'Outfit',sans-serif",fontWeight:900,fontSize:26,color:"#e8f4ff",
            letterSpacing:-.5,textShadow:"0 0 40px #4a9eff66",marginTop:6}}>Trust Integrity</div>
          <div style={{fontSize:9,color:"#243a5e",letterSpacing:4,fontFamily:"monospace",marginTop:4}}>
            REVIEW INTEGRITY PLATFORM
          </div>
          {/* Brand row */}
          <div style={{display:"flex",justifyContent:"center",gap:20,marginTop:16}}>
            {[["▶","#ff0000","YouTube"],["◉","#4285f4","GMaps"],["Ƶ","#e23744","Zomato"],["⊛","#fc8019","Swiggy"]].map(([ic,c,lb])=>(
              <div key={lb} style={{textAlign:"center"}}>
                <div style={{fontSize:20,color:c,filter:`drop-shadow(0 0 8px ${c}88)`,fontFamily:"monospace",fontWeight:700}}>{ic}</div>
                <div style={{fontSize:8,color:c+"bb",letterSpacing:1,fontFamily:"monospace",marginTop:2}}>{lb}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Card */}
        <div style={{background:"rgba(4,8,20,0.93)",border:"1px solid #172840",borderRadius:16,
          padding:30,backdropFilter:"blur(24px)",boxShadow:"0 0 80px #4a9eff18,0 24px 64px #00000099"}}>

          {/* Tab strip (login / register) */}
          {(mode==="login"||mode==="register") && (
            <div style={{display:"flex",gap:4,background:"rgba(8,14,30,.7)",borderRadius:10,
              padding:4,marginBottom:22,border:"1px solid #0e1c30"}}>
              {["login","register"].map(m=>(
                <button key={m} onClick={()=>go(m)} style={{
                  flex:1,background:mode===m?"rgba(74,154,255,.14)":"transparent",
                  border:`1px solid ${mode===m?"#1e3a5f":"transparent"}`,
                  color:mode===m?"#4a9eff":"#243a5e",borderRadius:7,padding:"8px 0",
                  cursor:"pointer",fontSize:10,fontFamily:"monospace",fontWeight:700,
                  letterSpacing:2,textTransform:"uppercase",transition:"all .2s",
                }}>{m==="login"?"🔐 LOGIN":"✨ REGISTER"}</button>
              ))}
            </div>
          )}

          {/* Sub-mode titles */}
          {mode==="forgot" && <div style={{color:"#4a9eff",fontSize:13,fontWeight:700,fontFamily:"monospace",marginBottom:16}}>🔑 FORGOT PASSWORD</div>}
          {mode==="otp"    && <div style={{color:"#f5a623",fontSize:13,fontWeight:700,fontFamily:"monospace",marginBottom:16}}>📱 VERIFY OTP</div>}
          {mode==="reset"  && <div style={{color:"#00e5a0",fontSize:13,fontWeight:700,fontFamily:"monospace",marginBottom:16}}>🔒 SET NEW PASSWORD</div>}

          <Msg text={ok}  ok={true}/>
          <Msg text={err} ok={false}/>

          {/* LOGIN */}
          {mode==="login" && <>
            <FInput label="EMAIL" type="email" value={email} onChange={setEmail} placeholder="you@email.com"/>
            <FInput label="PASSWORD" type="password" value={pass} onChange={setPass} placeholder="••••••••"/>
            <div style={{textAlign:"right",marginTop:-8,marginBottom:14}}>
              <span onClick={()=>go("forgot")} style={{fontSize:11,color:"#2a5a8e",cursor:"pointer",fontFamily:"monospace",
                textDecoration:"underline",textDecorationColor:"#2a5a8e44"}}>Forgot password?</span>
            </div>
            <Btn onClick={doLogin} loading={load}>▶  SIGN IN</Btn>
          </>}

          {/* REGISTER */}
          {mode==="register" && <>
            <FInput label="FULL NAME" value={name} onChange={setName} placeholder="Your name"/>
            <FInput label="EMAIL" type="email" value={email} onChange={setEmail} placeholder="you@email.com"/>
            <FInput label="PASSWORD (min 6 chars)" type="password" value={pass} onChange={setPass} placeholder="••••••••"/>
            <Btn onClick={doRegister} loading={load} color="#00e5a0">✓  CREATE ACCOUNT</Btn>
          </>}

          {/* FORGOT */}
          {mode==="forgot" && <>
            <FInput label="YOUR REGISTERED EMAIL" type="email" value={email} onChange={setEmail} placeholder="you@email.com"/>
            <Btn onClick={doSendOtp} loading={load}>📩  SEND OTP</Btn>
            <div style={{textAlign:"center",marginTop:12}}>
              <span onClick={()=>go("login")} style={{fontSize:11,color:"#2a5a8e",cursor:"pointer",fontFamily:"monospace"}}>← Back to login</span>
            </div>
          </>}

          {/* OTP */}
          {mode==="otp" && <>
            <FInput label="ENTER 6-DIGIT OTP" value={otp} onChange={setOtp} placeholder="123456"/>
            <Btn onClick={doVerifyOtp} loading={load} color="#f5a623">🔓  VERIFY OTP</Btn>
          </>}

          {/* RESET */}
          {mode==="reset" && <>
            <FInput label="NEW PASSWORD" type="password" value={np} onChange={setNp} placeholder="••••••••"/>
            <Btn onClick={doReset} loading={load} color="#00e5a0">🔒  RESET PASSWORD</Btn>
          </>}
        </div>
      </div>
    </div>
  );
}
