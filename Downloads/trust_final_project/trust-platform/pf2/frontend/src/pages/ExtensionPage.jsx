import React, { useState, useEffect } from "react";

export default function ExtensionPage() {
  const [installed, setInstalled] = useState(false);

  // Try to detect if extension is installed
  useEffect(() => {
    // Extensions inject a known class — check for it
    const check = document.querySelector(".ti-badge");
    if (check) setInstalled(true);
  }, []);

  const steps = [
    {
      num: "1",
      title: "Open Chrome Extensions",
      desc: <>Type <code style={{background:"#1e293b",padding:"2px 6px",borderRadius:"4px",color:"#a5b4fc"}}>chrome://extensions</code> in the Chrome address bar and press Enter</>,
    },
    {
      num: "2",
      title: "Enable Developer Mode",
      desc: "Toggle Developer mode ON in the top-right corner of the extensions page",
    },
    {
      num: "3",
      title: 'Click "Load unpacked"',
      desc: <>Browse to your project folder → select the <code style={{background:"#1e293b",padding:"2px 6px",borderRadius:"4px",color:"#a5b4fc"}}>chrome-extension</code> folder → click Select Folder</>,
    },
    {
      num: "4",
      title: "Done — Open Any Platform",
      desc: "Go to Zomato, Swiggy, or Google Maps. Reviews will be automatically highlighted!",
    },
  ];

  const features = [
    { icon: "🤖", title: "Fake Reviews",      desc: "AI detects paid and bot reviews" },
    { icon: "🚫", title: "Abusive Comments",  desc: "Toxic language flagged instantly" },
    { icon: "📋", title: "Copy-Paste Bots",   desc: "Duplicate review campaigns caught" },
    { icon: "✅", title: "Genuine Reviews",    desc: "Real reviews clearly marked green" },
    { icon: "🖼️", title: "Image Analysis",    desc: "Detects fake or reused photos" },
    { icon: "📊", title: "Live Stats",         desc: "See counts in the extension popup" },
  ];

  return (
    <div style={{ maxWidth: 680, margin: "0 auto", padding: "32px 20px" }}>
      {/* Header */}
      <div style={{ textAlign: "center", marginBottom: 36 }}>
        <div style={{ fontSize: 56, marginBottom: 12 }}>🛡️</div>
        <h1 style={{ fontSize: 28, fontWeight: 800, color: "#f1f5f9", marginBottom: 8 }}>
          Trust Integrity Extension
        </h1>
        <p style={{ color: "#94a3b8", fontSize: 15 }}>
          Install once — highlights suspicious reviews automatically on Zomato, Swiggy & Google Maps
        </p>
      </div>

      {/* Installed banner */}
      {installed && (
        <div style={{
          background: "#052e16", border: "1px solid #16a34a",
          borderRadius: 12, padding: "14px 20px", marginBottom: 28,
          color: "#4ade80", fontWeight: 600, textAlign: "center",
        }}>
          ✅ Extension is installed and active!
        </div>
      )}

      {/* Features grid */}
      <div style={{
        display: "grid", gridTemplateColumns: "repeat(3,1fr)",
        gap: 12, marginBottom: 32,
      }}>
        {features.map((f, i) => (
          <div key={i} style={{
            background: "#1e293b", borderRadius: 12, padding: "16px 14px",
            border: "1px solid #334155",
          }}>
            <div style={{ fontSize: 24, marginBottom: 8 }}>{f.icon}</div>
            <div style={{ fontWeight: 700, fontSize: 13, color: "#f1f5f9", marginBottom: 4 }}>
              {f.title}
            </div>
            <div style={{ fontSize: 11, color: "#94a3b8" }}>{f.desc}</div>
          </div>
        ))}
      </div>

      {/* Install steps */}
      <div style={{
        background: "#1e293b", borderRadius: 16, padding: 28,
        border: "1px solid #334155", marginBottom: 24,
      }}>
        <h2 style={{ fontSize: 18, fontWeight: 700, marginBottom: 20, color: "#f1f5f9" }}>
          📦 Install in 4 Steps
        </h2>
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {steps.map((step, i) => (
            <div key={i} style={{
              display: "flex", gap: 16, alignItems: "flex-start",
              background: "#0f172a", borderRadius: 10, padding: 16,
              border: "1px solid #1e293b",
            }}>
              <div style={{
                width: 32, height: 32, borderRadius: "50%",
                background: "linear-gradient(135deg,#3b82f6,#7c3aed)",
                display: "flex", alignItems: "center", justifyContent: "center",
                fontWeight: 800, fontSize: 14, flexShrink: 0, color: "white",
              }}>
                {step.num}
              </div>
              <div>
                <div style={{ fontWeight: 700, fontSize: 14, color: "#f1f5f9", marginBottom: 4 }}>
                  {step.title}
                </div>
                <div style={{ fontSize: 12, color: "#94a3b8", lineHeight: 1.6 }}>
                  {step.desc}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Open extensions button */}
      <button
        onClick={() => window.open("chrome://extensions", "_blank")}
        style={{
          display: "block", width: "100%",
          background: "linear-gradient(135deg,#2563eb,#7c3aed)",
          color: "white", border: "none", borderRadius: 12,
          padding: 16, fontSize: 16, fontWeight: 700, cursor: "pointer",
          marginBottom: 12,
        }}
      >
        📦 Open Chrome Extensions Page
      </button>

      <p style={{ textAlign: "center", fontSize: 12, color: "#475569", lineHeight: 1.6 }}>
        The extension only connects to <strong style={{color:"#94a3b8"}}>localhost:8000</strong> — your local system.<br/>
        No data is sent to any external server. 100% private.
      </p>

      {/* What it looks like */}
      <div style={{
        marginTop: 32, background: "#1e293b", borderRadius: 16,
        padding: 24, border: "1px solid #334155",
      }}>
        <h3 style={{ fontSize: 16, fontWeight: 700, marginBottom: 16, color: "#f1f5f9" }}>
          What it looks like on Zomato / Swiggy / Google Maps
        </h3>
        {/* Fake badge preview */}
        <div style={{
          background: "#fff7ed", border: "1.5px solid #fed7aa",
          borderRadius: 8, padding: "10px 14px", marginBottom: 10,
          display: "flex", alignItems: "center", justifyContent: "space-between",
          gap: 10,
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ fontSize: 18 }}>🤖</span>
            <div>
              <div style={{ fontWeight: 700, fontSize: 13, color: "#9a3412" }}>
                Suspicious / Fake Review
              </div>
              <div style={{ fontSize: 11, color: "#c2410c" }}>Confidence: 87%</div>
            </div>
          </div>
          <span style={{
            background: "#dc2626", color: "white", padding: "4px 10px",
            borderRadius: 6, fontSize: 11, fontWeight: 700,
          }}>Report →</span>
        </div>
        {/* Abusive badge preview */}
        <div style={{
          background: "#fef2f2", border: "1.5px solid #fca5a5",
          borderRadius: 8, padding: "10px 14px", marginBottom: 10,
          display: "flex", alignItems: "center", justifyContent: "space-between",
          gap: 10,
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ fontSize: 18 }}>🚫</span>
            <div>
              <div style={{ fontWeight: 700, fontSize: 13, color: "#991b1b" }}>
                Abusive Review Detected
              </div>
              <div style={{ fontSize: 11, color: "#b91c1c" }}>Toxicity score: 92%</div>
            </div>
          </div>
          <span style={{
            background: "#dc2626", color: "white", padding: "4px 10px",
            borderRadius: 6, fontSize: 11, fontWeight: 700,
          }}>Report →</span>
        </div>
        {/* Clean badge preview */}
        <div style={{
          background: "#f0fdf4", border: "1.5px solid #bbf7d0",
          borderRadius: 8, padding: "10px 14px",
          display: "flex", alignItems: "center", gap: 10,
        }}>
          <span style={{ fontSize: 18 }}>✅</span>
          <div>
            <div style={{ fontWeight: 700, fontSize: 13, color: "#14532d" }}>
              Looks Genuine
            </div>
            <div style={{ fontSize: 11, color: "#166534" }}>Trust score: 82%</div>
          </div>
        </div>
      </div>
    </div>
  );
}
