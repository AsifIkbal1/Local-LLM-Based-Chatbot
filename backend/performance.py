from __future__ import annotations

from datetime import datetime, timezone
import os
import platform
import threading
from typing import Any, Dict, List, Optional


NS_PER_SECOND = 1_000_000_000.0
NS_PER_MS = 1_000_000.0


def _ns_to_s(value: Optional[int]) -> Optional[float]:
    if value is None or value < 0:
        return None
    return round(value / NS_PER_SECOND, 3)


def _ns_to_ms(value: Optional[int]) -> Optional[float]:
    if value is None or value < 0:
        return None
    return round(value / NS_PER_MS, 2)


def compute_metrics(
    raw_metrics: Dict[str, Any],
    context_info: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:


    eval_count = raw_metrics.get("eval_count")
    eval_duration_ns = raw_metrics.get("eval_duration")
    prompt_eval_count = raw_metrics.get("prompt_eval_count")
    prompt_eval_duration_ns = raw_metrics.get("prompt_eval_duration")
    load_duration_ns = raw_metrics.get("load_duration")
    total_duration_ns = raw_metrics.get("total_duration")
    wall_time_s = raw_metrics.get("wall_time_s")

    tokens_per_second: Optional[float] = None
    if isinstance(eval_count, int) and isinstance(eval_duration_ns, int) and eval_duration_ns > 0:
        tokens_per_second = round(eval_count / (eval_duration_ns / NS_PER_SECOND), 2)

    prompt_tokens_per_second: Optional[float] = None
    if (
        isinstance(prompt_eval_count, int)
        and isinstance(prompt_eval_duration_ns, int)
        and prompt_eval_duration_ns > 0
    ):
        prompt_tokens_per_second = round(
            prompt_eval_count / (prompt_eval_duration_ns / NS_PER_SECOND), 2
        )

    load_duration_ms = _ns_to_ms(load_duration_ns)
    total_duration_s = _ns_to_s(total_duration_ns)
    response_time_s = (
        round(float(wall_time_s), 3)
        if wall_time_s is not None
        else total_duration_s
    )


    is_cold_load = bool(load_duration_ms is not None and load_duration_ms >= 500.0)

    metrics: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "model": raw_metrics.get("model", "unknown"),
        "response_time_s": response_time_s,
        "total_duration_s": total_duration_s,
        "load_duration_ms": load_duration_ms,
        "is_cold_load": is_cold_load,
        "prompt_eval_count": prompt_eval_count,
        "prompt_eval_duration_ms": _ns_to_ms(prompt_eval_duration_ns),
        "prompt_tokens_per_second": prompt_tokens_per_second,
        "eval_count": eval_count,
        "eval_duration_s": _ns_to_s(eval_duration_ns),
        "tokens_per_second": tokens_per_second,
        "done_reason": raw_metrics.get("done_reason"),
    }

    if context_info:
        metrics["context"] = context_info

    return metrics


class PerformanceTracker:


    def __init__(self, max_records: int = 200):
        self.max_records = max_records
        self._records: List[Dict[str, Any]] = []
        self._lock = threading.RLock()
        self._hardware_info = {
            "os": f"{platform.system()} {platform.release()}",
            "architecture": platform.machine(),
            "python_version": platform.python_version(),
            "logical_cpus": os.cpu_count(),
        }

    def record(
        self,
        raw_metrics: Dict[str, Any],
        context_info: Optional[Dict[str, int]] = None,
    ) -> Dict[str, Any]:
        metrics = compute_metrics(raw_metrics, context_info=context_info)
        with self._lock:
            self._records.append(metrics)
            if len(self._records) > self.max_records:
                self._records = self._records[-self.max_records :]
        return metrics

    def get_summary(self) -> Dict[str, Any]:

        with self._lock:
            records = list(self._records)

        by_model: Dict[str, List[Dict[str, Any]]] = {}
        for rec in records:
            by_model.setdefault(rec["model"], []).append(rec)

        model_stats: Dict[str, Dict[str, Any]] = {}
        for model_name, items in by_model.items():
            latencies = [i["response_time_s"] for i in items if i["response_time_s"] is not None]
            tps_vals = [i["tokens_per_second"] for i in items if i["tokens_per_second"] is not None]
            eval_counts = [i["eval_count"] for i in items if i["eval_count"] is not None]
            load_vals = [i["load_duration_ms"] for i in items if i["load_duration_ms"] is not None]

            model_stats[model_name] = {
                "requests": len(items),
                "avg_response_time_s": round(sum(latencies) / len(latencies), 3) if latencies else None,
                "avg_tokens_per_second": round(sum(tps_vals) / len(tps_vals), 2) if tps_vals else None,
                "avg_eval_tokens": round(sum(eval_counts) / len(eval_counts), 1) if eval_counts else None,
                "max_load_duration_ms": max(load_vals) if load_vals else None,
            }

        return {
            "hardware": self._hardware_info,
            "total_requests": len(records),
            "by_model": model_stats,
            "recent": records[-20:],
        }
