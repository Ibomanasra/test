"""عمليات التجارب والقوالب: حفظ، فتح، نسخ وتعديل، حذف، قائمة، تصدير."""
from __future__ import annotations

import datetime as dt
import json
from typing import Any

import numpy as np

from .db import connect


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def _to_jsonable(o: Any):
    if isinstance(o, dict):
        return {str(k): _to_jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_to_jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def dumps(o: Any) -> str:
    return json.dumps(_to_jsonable(o), ensure_ascii=False)


def save_experiment(name: str, result: dict, summary: dict, *, notes: str = "", analysis: dict | None = None,
                    parent_id: int | None = None, kind: str = "steady", db=None) -> int:
    name = (name or "").strip()
    if not name:
        raise ValueError("اسم التجربة مطلوب.")
    con = connect(db)
    slim = {k: v for k, v in result.items() if k != "profiles"}
    with con:
        cur = con.execute(
            "INSERT INTO experiments (name, created_at, process, raw_material, params_json, summary_json, results_json,"
            " analysis_json, notes, parent_id, kind) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (name, _now(), result["process"], result["params"].get("raw_material"), dumps(result["params"]),
             dumps(summary), dumps(slim), dumps(analysis or {}), notes, parent_id, kind))
    return int(cur.lastrowid)


def _row(r) -> dict:
    d = dict(r)
    for k in ("params_json", "summary_json", "results_json", "analysis_json"):
        if d.get(k):
            d[k[:-5]] = json.loads(d[k])
        d.pop(k, None)
    return d


def list_experiments(db=None) -> list[dict]:
    con = connect(db)
    rows = con.execute("SELECT * FROM experiments ORDER BY id DESC").fetchall()
    return [_row(r) for r in rows]


def get_experiment(exp_id: int, db=None) -> dict | None:
    con = connect(db)
    r = con.execute("SELECT * FROM experiments WHERE id=?", (int(exp_id),)).fetchone()
    return _row(r) if r else None


def delete_experiment(exp_id: int, db=None) -> bool:
    con = connect(db)
    with con:
        cur = con.execute("DELETE FROM experiments WHERE id=?", (int(exp_id),))
    return cur.rowcount > 0


def rename_experiment(exp_id: int, name: str, notes: str | None = None, db=None) -> None:
    if not name.strip():
        raise ValueError("اسم التجربة مطلوب.")
    con = connect(db)
    with con:
        if notes is None:
            con.execute("UPDATE experiments SET name=? WHERE id=?", (name.strip(), int(exp_id)))
        else:
            con.execute("UPDATE experiments SET name=?, notes=? WHERE id=?", (name.strip(), notes, int(exp_id)))


def count_experiments(db=None) -> dict:
    con = connect(db)
    total = con.execute("SELECT COUNT(*) FROM experiments").fetchone()[0]
    by = dict(con.execute("SELECT process, COUNT(*) FROM experiments GROUP BY process").fetchall())
    return {"total": total, "viscose": by.get("viscose", 0), "cupro": by.get("cupro", 0)}


# ---------------- القوالب ----------------

def save_template(name: str, params: dict, db=None) -> int:
    name = (name or "").strip()
    if not name:
        raise ValueError("اسم القالب مطلوب.")
    con = connect(db)
    with con:
        cur = con.execute(
            "INSERT INTO templates (name, created_at, params_json) VALUES (?,?,?) "
            "ON CONFLICT(name) DO UPDATE SET params_json=excluded.params_json, created_at=excluded.created_at",
            (name, _now(), dumps(params)))
    return int(cur.lastrowid or 0)


def list_templates(db=None) -> list[dict]:
    con = connect(db)
    return [{"id": r["id"], "name": r["name"], "created_at": r["created_at"], "params": json.loads(r["params_json"])}
            for r in con.execute("SELECT * FROM templates ORDER BY name").fetchall()]


def delete_template(tid: int, db=None) -> None:
    con = connect(db)
    with con:
        con.execute("DELETE FROM templates WHERE id=?", (int(tid),))


def save_quiz_result(score: float, total: int, db=None) -> None:
    con = connect(db)
    with con:
        con.execute("INSERT INTO quiz_results (created_at, score, total) VALUES (?,?,?)", (_now(), score, total))
