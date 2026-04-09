// frontend/src/hooks/useAnalysis.js
import { useState } from "react";

const API = process.env.REACT_APP_API_URL || "http://localhost:8000";

export function useAnalysis() {
  const [result, setResult]   = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError]     = useState(null);

  const analyze = async (text, rating = 3.0, imageUrl = null) => {
    setLoading(true); setError(null); setResult(null);
    try {
      const res = await fetch(`${API}/api/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, rating, image_url: imageUrl || null }),
      });
      if (!res.ok) throw new Error(`API Error ${res.status}: ${await res.text()}`);
      setResult(await res.json());
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return { result, loading, error, analyze };
}

export function useStats() {
  const [stats, setStats]   = useState(null);
  const [loading, setLoading] = useState(false);

  const fetchStats = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/api/stats`);
      setStats(await res.json());
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  };

  return { stats, loading, fetchStats };
}

export function useQueue() {
  const [queue, setQueue]   = useState([]);
  const [loading, setLoading] = useState(false);

  const fetchQueue = async (status = null) => {
    setLoading(true);
    try {
      const url = `${API}/api/moderation/queue` + (status ? `?status=${status}` : "");
      const res = await fetch(url);
      setQueue(await res.json());
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  };

  const takeAction = async (reviewId, action) => {
    await fetch(`${API}/api/moderation/action`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ review_id: reviewId, action, moderator: "admin" }),
    });
    fetchQueue();
  };

  return { queue, loading, fetchQueue, takeAction };
}
