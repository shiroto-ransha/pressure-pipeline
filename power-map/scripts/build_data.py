"""data/*.json を検証し、表示用の site/data/power-map.json を作る（設計書 §5・§6）。

- ルートの overall_confidence を区間の最低確度から決める
- 道全体の直近12か月の発電量で電源種別を順位付けし、上位5種別＋「その他」の色を割り当てる
- 検証（月数が12、割合の合計が1、全数値に出典ID）に通らなければ何も書かずに終了コード1
- roll_window() は月次更新で「最新月を足して最も古い月を消す」処理。最新月がなければ例外で止める

使い方: python power-map/scripts/build_data.py [--check]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "site" / "data" / "power-map.json"

WINDOW = 12
TOTAL_ID = "hokkaido_total"
FUELS = ["coal", "lng", "oil", "hydro", "wind", "solar", "geothermal", "biomass", "nuclear"]
CONFIDENCE_ORDER = {"undetermined": 0, "estimated": 1, "actual": 2}
# 順位 → 色トークン（設計書 §5 の表）。6番目が「その他」
RANK_TOKENS = ["ink", "ink-muted", "grid-major", "grid-minor", "ground", "paper"]
TOP_N = 5


def overall_confidence(segments: list[dict]) -> str:
    """区間の中で最も低い確度を取る。"""
    return min((s["confidence"] for s in segments), key=CONFIDENCE_ORDER.__getitem__)


def months_of(shares: list[dict], plant_id: str = TOTAL_ID) -> list[str]:
    return sorted({r["month"] for r in shares if r["plant_id"] == plant_id})


def roll_window(shares: list[dict], new_records: list[dict], window: int = WINDOW) -> list[dict]:
    """最新月を足すのと同時に、window か月より古い月を消す。

    new_records に道全体の新しい月が無ければ（取得失敗）、古い月も消さずに ValueError で止める。
    """
    current = months_of(shares)
    new_total = [r for r in new_records if r["plant_id"] == TOTAL_ID]
    if not new_total:
        raise ValueError("最新月の道全体データがありません。古い月も消さずに止めます")
    new_months = sorted({r["month"] for r in new_total})
    if current and new_months[0] <= current[-1]:
        raise ValueError(f"新しい月 {new_months[0]} が既存の最新月 {current[-1]} 以前です")
    keep = sorted(set(current) | set(new_months))[-window:]
    return [r for r in shares + new_records if r["month"] in keep]


def fuel_totals(shares: list[dict]) -> dict[str, float]:
    totals = {f: 0.0 for f in FUELS}
    for r in shares:
        if r["plant_id"] != TOTAL_ID:
            continue
        for fuel, share in r["shares"].items():
            totals[fuel] += share * r["generation_mwh"]
    return totals


def color_ranking(shares: list[dict]) -> dict:
    """道全体の発電量順に上位5種別へ1色ずつ、6位以下を「その他」にまとめる。

    発電量0の種別（停止中の原子力など）は順位に関わらず「その他」に入れる。
    """
    totals = fuel_totals(shares)
    ordered = sorted(FUELS, key=lambda f: (-totals[f], FUELS.index(f)))
    top = [f for f in ordered if totals[f] > 0][:TOP_N]
    other = [f for f in ordered if f not in top]
    months = months_of(shares)
    return {
        "period": {"from": months[0], "to": months[-1]} if months else None,
        "groups": [{"rank": i + 1, "token": RANK_TOKENS[i], "fuels": [f]} for i, f in enumerate(top)]
        + [{"rank": "other", "token": RANK_TOKENS[-1], "fuels": other}],
        "totals_mwh": {f: round(totals[f]) for f in ordered},
    }


def numeric_records(bundle: dict) -> list[tuple[str, dict]]:
    """数値を持つレコード（発電所・発電割合・港の輸入量）を列挙する。"""
    recs = [(f"power_plants[{p['id']}]", p) for p in bundle["power_plants"]]
    recs += [(f"generation_shares[{r['plant_id']} {r['month']}]", r) for r in bundle["generation_shares"]]
    recs += [(f"ports[{p['id']}].imports[{i}]", imp)
             for p in bundle["ports"] for i, imp in enumerate(p["imports"])]
    return recs


def validate(bundle: dict) -> list[str]:
    errors: list[str] = []
    shares = bundle["generation_shares"]

    months = months_of(shares)
    if len(months) != WINDOW:
        errors.append(f"道全体の月数が{WINDOW}ではありません: {len(months)}")

    for r in shares:
        total = sum(r["shares"].values())
        if abs(total - 1) > 1e-3:
            errors.append(f"割合の合計が1ではありません: {r['plant_id']} {r['month']} = {total:.4f}")
        unknown = set(r["shares"]) - set(FUELS)
        if unknown:
            errors.append(f"未知の電源種別: {r['plant_id']} {r['month']} {sorted(unknown)}")

    source_ids = {s["id"] for s in bundle["sources"]}
    for path, rec in numeric_records(bundle):
        sid = rec.get("source_id")
        if not sid:
            errors.append(f"出典IDがありません: {path}")
        elif sid not in source_ids:
            errors.append(f"出典IDが sources にありません: {path} → {sid}")

    for route in bundle["routes"]:
        for seg in route["segments"]:
            if seg["confidence"] == "actual" and seg.get("source_id") not in source_ids:
                errors.append(f"実データ区間に出典がありません: {route['id']} {seg['from']}→{seg['to']}")
            if seg["confidence"] != "actual" and not seg.get("logic"):
                errors.append(f"推定・未確定区間に根拠がありません: {route['id']} {seg['from']}→{seg['to']}")
        if route.get("estimated_tonnes") is not None and not route.get("estimation_formula"):
            errors.append(f"推定値に計算式がありません: {route['id']}")
    return errors


def load() -> dict:
    keys = ["power_plants", "generation_shares", "ports", "countries", "routes", "sources"]
    return {k: json.loads((DATA / f"{k}.json").read_text(encoding="utf-8")) for k in keys}


def build(bundle: dict) -> dict:
    for route in bundle["routes"]:
        route["overall_confidence"] = overall_confidence(route["segments"])
    bundle["color_ranking"] = color_ranking(bundle["generation_shares"])
    bundle["months"] = months_of(bundle["generation_shares"])
    return bundle


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="検証だけして書き出さない")
    args = ap.parse_args(argv)
    bundle = build(load())
    errors = validate(bundle)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1
    if not args.check:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(bundle, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"wrote {OUT.relative_to(ROOT)}")
    else:
        print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
