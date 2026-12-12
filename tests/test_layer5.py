"""Layer 5: signal history file used by the dashboard."""
import json

import engine.run as run


def _latest(week, regime="neutral"):
    return {"week": week, "params_version": "1.6.1", "regime": regime, "score": 0,
            "inputs": {"spy": 700.0},
            "next_week": {"etf": {"orders": {"effective_weight": {"SPY": 0.5, "QQQ": 0.5},
                                             "positions": {"SPY": {"shares": 70}}},
                                  "vol_scale": 1.0, "kill_switch_active": False}}}


def test_history_one_row_per_week_and_capped(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "OUT", tmp_path)
    run._append_history(_latest("2026-12-04"))
    run._append_history(_latest("2026-12-11"))
    run._append_history(_latest("2026-12-11", "risk_on"))  # same-week rerun replaces
    rows = json.loads((tmp_path / "signal_history.json").read_text())
    assert [r["week"] for r in rows] == ["2026-12-04", "2026-12-11"]
    assert rows[-1]["regime"] == "risk_on"
    for i in range(120):
        run._append_history(_latest(f"2030-{1 + i // 28:02d}-{1 + i % 28:02d}"))
    rows = json.loads((tmp_path / "signal_history.json").read_text())
    assert len(rows) == 104


def test_dashboard_is_ascii_and_self_contained():
    html = (run.ROOT / "index.html").read_text()
    html.encode("ascii")
    assert "<script src=" not in html and "<link " not in html
