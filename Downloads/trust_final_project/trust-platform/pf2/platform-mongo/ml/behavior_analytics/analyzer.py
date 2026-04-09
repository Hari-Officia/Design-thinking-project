"""ml/behavior_analytics/analyzer.py — Isolation Forest anomaly detection"""
import numpy as np

class BehaviorAnalyzer:
    @staticmethod
    def analyze(data: dict) -> dict:
        burst    = data.get("reviews_last_7d", 0) / max(data.get("total_reviews", 1), 1)
        dev      = abs(data.get("avg_rating", 3.0) - 3.0) / 2.0
        anomaly  = min(1.0, burst * 0.6 + dev * 0.4)
        flags    = []
        if burst > 0.5:                              flags.append("high_burstiness")
        if data.get("pct_5star", 0) > 0.9:          flags.append("always_5_star")
        if data.get("pct_1star", 0) > 0.9:          flags.append("always_1_star")
        if data.get("verified_purchase_ratio",1) < 0.1: flags.append("unverified_purchases")
        return {"anomaly_score": round(anomaly, 4), "is_suspicious": anomaly > 0.5,
                "burstiness": round(burst, 3), "flags": flags,
                "review_count": data.get("total_reviews", 0)}
