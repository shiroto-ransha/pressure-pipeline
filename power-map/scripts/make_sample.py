"""PoC 用のダミーデータを data/ に書き出す。

発電所名と位置は実在の発電所のおおよその位置だが、出力・発電量・輸入量・割合はすべてダミー。
本番では各出典の取込処理に置き換える。
"""
from __future__ import annotations

import json
import math
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

# 直近12か月（2025-11 〜 2026-10）
MONTHS = [f"{y}-{m:02d}" for y, m in
          [(2025, 11), (2025, 12)] + [(2026, m) for m in range(1, 11)]]

SOURCES = [
    {"id": "src_sample", "title": "PoC用ダミーデータ", "publisher": "ダミー",
     "period": "2025-11〜2026-10", "retrieved_at": "2026-12-02", "url": ""},
    {"id": "src_occto", "title": "ユニット別発電実績公開（ダミー値）", "publisher": "電力広域的運営推進機関",
     "period": "2025-11〜2026-10", "retrieved_at": "2026-12-02",
     "url": "https://www.occto.or.jp/occtosystem2/files/20240326_yhks.pdf"},
    {"id": "src_enecho", "title": "電力調査統計（ダミー値）", "publisher": "資源エネルギー庁",
     "period": "2025-11〜2026-10", "retrieved_at": "2026-12-02", "url": ""},
    {"id": "src_port", "title": "港湾統計 年報（ダミー値）", "publisher": "国土交通省",
     "period": "2025", "retrieved_at": "2026-12-02", "url": ""},
    {"id": "src_operator", "title": "事業者公表資料（ダミー）", "publisher": "ダミー",
     "period": "2025", "retrieved_at": "2026-12-02", "url": ""},
]

# id, 名前, 事業者, 燃料, 出力MW, 緯度, 経度, 位置精度, 状態
PLANTS = [
    ("pp_tomatoatsuma", "苫東厚真発電所", "北海道電力", "coal", 1650, 42.600, 141.830, "estimated", "operating"),
    ("pp_sunagawa", "砂川発電所", "北海道電力", "coal", 250, 43.480, 141.900, "estimated", "operating"),
    ("pp_ishikari", "石狩湾新港発電所", "北海道電力", "lng", 569, 43.220, 141.270, "estimated", "operating"),
    ("pp_shiriuchi", "知内発電所", "北海道電力", "oil", 700, 41.580, 140.400, "estimated", "operating"),
    ("pp_tomari", "泊発電所", "北海道電力", "nuclear", 2070, 43.040, 140.510, "estimated", "suspended"),
    ("pp_kyogoku", "京極発電所", "北海道電力", "hydro", 400, 42.870, 140.880, "estimated", "operating"),
    ("pp_mori", "森発電所", "北海道電力", "geothermal", 25, 42.060, 140.550, "estimated", "operating"),
    ("pp_muroran_bio", "室蘭バイオマス発電所（仮）", "（ダミー）", "biomass", 75, 42.330, 140.970, "estimated", "operating"),
    ("pp_soya_wind", "宗谷岬ウインドファーム", "（ダミー）", "wind", 57, 45.500, 141.930, "estimated", "operating"),
    ("pp_abira_solar", "苫東安平ソーラーパーク（仮）", "（ダミー）", "solar", 111, 42.650, 141.850, "estimated", "operating"),
]

# 10万kW以上で月別実績を出す発電所（OCCTO 相当）。泊は停止中で0。
LARGE = {"pp_tomatoatsuma", "pp_sunagawa", "pp_ishikari", "pp_shiriuchi", "pp_tomari", "pp_kyogoku",
         "pp_abira_solar"}
# 欠落月の例（「未確定」表示の確認用）
MISSING = {("pp_sunagawa", "2026-07")}

# 道全体の電源別発電量の基準（GWh/月、ダミー）と季節変動
TOTAL_BASE = {"coal": 1300, "lng": 380, "oil": 260, "hydro": 520, "wind": 230, "solar": 170,
              "geothermal": 12, "biomass": 110, "nuclear": 0}

PORTS = [
    {"id": "port_tomakomai", "name": "苫小牧港", "location": {"lat": 42.630, "lon": 141.620},
     "imports": [
         {"commodity": "coal", "country": "AU", "period": "2025", "tonnes": 3000000, "source_id": "src_port"},
         {"commodity": "coal", "country": "ID", "period": "2025", "tonnes": 1000000, "source_id": "src_port"},
         {"commodity": "oil", "country": "AE", "period": "2025", "tonnes": 400000, "source_id": "src_port"},
     ]},
    {"id": "port_ishikari", "name": "石狩湾新港", "location": {"lat": 43.210, "lon": 141.300},
     "imports": [
         {"commodity": "lng", "country": "MY", "period": "2025", "tonnes": 500000, "source_id": "src_port"},
         {"commodity": "lng", "country": "AU", "period": "2025", "tonnes": 300000, "source_id": "src_port"},
     ]},
    {"id": "port_muroran", "name": "室蘭港", "location": {"lat": 42.340, "lon": 140.950},
     "imports": [
         {"commodity": "biomass", "country": "ID", "period": "2025", "tonnes": 200000, "source_id": "src_port"},
     ]},
    {"id": "port_hakodate", "name": "函館港", "location": {"lat": 41.780, "lon": 140.720},
     "imports": []},
]

COUNTRIES = {
    "AU": {"name": "オーストラリア", "lat": -32.92, "lon": 151.78},
    "ID": {"name": "インドネシア", "lat": -1.20, "lon": 116.80},
    "MY": {"name": "マレーシア", "lat": 3.17, "lon": 113.04},
    "AE": {"name": "アラブ首長国連邦", "lat": 24.45, "lon": 54.38},
}

ROUTES = [
    {"id": "rt_001", "plant_id": "pp_tomatoatsuma", "commodity": "coal",
     "segments": [
         {"from": "country:AU", "to": "port_tomakomai", "confidence": "actual", "source_id": "src_port"},
         {"from": "port_tomakomai", "to": "pp_tomatoatsuma", "confidence": "estimated",
          "logic": "港からの距離と輸入品目が一致"}],
     "estimated_tonnes": 2250000, "estimation_formula": "港の国別比率(AU 0.75) × 推定使用量 3,000,000t（2025年）"},
    {"id": "rt_002", "plant_id": "pp_tomatoatsuma", "commodity": "coal",
     "segments": [
         {"from": "country:ID", "to": "port_tomakomai", "confidence": "actual", "source_id": "src_port"},
         {"from": "port_tomakomai", "to": "pp_tomatoatsuma", "confidence": "estimated",
          "logic": "港からの距離と輸入品目が一致"}],
     "estimated_tonnes": 750000, "estimation_formula": "港の国別比率(ID 0.25) × 推定使用量 3,000,000t（2025年）"},
    {"id": "rt_003", "plant_id": "pp_ishikari", "commodity": "lng",
     "segments": [
         {"from": "country:MY", "to": "port_ishikari", "confidence": "actual", "source_id": "src_port"},
         {"from": "port_ishikari", "to": "pp_ishikari", "confidence": "actual", "source_id": "src_operator"}],
     "estimated_tonnes": None, "estimation_formula": None},
    {"id": "rt_004", "plant_id": "pp_muroran_bio", "commodity": "biomass",
     "segments": [
         {"from": "country:ID", "to": "port_muroran", "confidence": "actual", "source_id": "src_port"},
         {"from": "port_muroran", "to": "pp_muroran_bio", "confidence": "estimated",
          "logic": "港からの距離と輸入品目が一致"}],
     "estimated_tonnes": 200000, "estimation_formula": "港の国別比率(ID 1.00) × 推定使用量 200,000t（2025年）"},
    {"id": "rt_005", "plant_id": "pp_shiriuchi", "commodity": "oil",
     "segments": [
         {"from": "country:AE", "to": "port_hakodate", "confidence": "undetermined",
          "logic": "函館港の品目別輸入が確認できない"},
         {"from": "port_hakodate", "to": "pp_shiriuchi", "confidence": "estimated",
          "logic": "最寄り港"}],
     "estimated_tonnes": None, "estimation_formula": None},
]


def seasonal(fuel: str, i: int) -> float:
    """月番号 i（0=11月）に応じた季節係数。"""
    month = (10 + i) % 12 + 1
    if fuel == "solar":
        return 0.6 + 0.8 * max(0.0, math.sin((month - 3) / 12 * 2 * math.pi + 0.3))
    if fuel == "hydro":
        return 1.4 if month in (4, 5, 6) else 0.85
    if fuel == "wind":
        return 1.25 if month in (11, 12, 1, 2, 3) else 0.8
    if fuel in ("coal", "lng", "oil"):
        return 1.15 if month in (12, 1, 2) else 0.95
    return 1.0


def build() -> dict:
    shares = []
    for i, month in enumerate(MONTHS):
        gen = {f: TOTAL_BASE[f] * seasonal(f, i) * 1000 for f in TOTAL_BASE}  # MWh
        total = sum(gen.values())
        s = {f: round(v / total, 4) for f, v in gen.items()}
        # 丸め誤差を最大の項目に寄せて合計を1にする
        top = max(s, key=s.get)
        s[top] = round(s[top] + (1 - sum(s.values())), 4)
        shares.append({"plant_id": "hokkaido_total", "month": month, "shares": s,
                       "generation_mwh": round(total), "source_id": "src_enecho"})
    for pid, _, _, fuel, mw, *_ in PLANTS:
        if pid not in LARGE:
            continue
        for i, month in enumerate(MONTHS):
            if (pid, month) in MISSING:
                continue
            factor = 0.0 if fuel == "nuclear" else 0.55 * seasonal(fuel, i)
            shares.append({"plant_id": pid, "month": month, "shares": {fuel: 1.0},
                           "generation_mwh": round(mw * 730 * factor), "source_id": "src_occto"})
    plants = [{"id": pid, "name": name, "operator": op, "fuel_type": fuel, "capacity_mw": mw,
               "location": {"lat": lat, "lon": lon, "precision": prec}, "status": status,
               "source_id": "src_sample"}
              for pid, name, op, fuel, mw, lat, lon, prec, status in PLANTS]
    return {"power_plants": plants, "generation_shares": shares, "ports": PORTS,
            "countries": COUNTRIES, "routes": ROUTES, "sources": SOURCES}


def main() -> None:
    DATA.mkdir(exist_ok=True)
    for key, value in build().items():
        (DATA / f"{key}.json").write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n",
                                          encoding="utf-8")
    print(f"wrote sample data to {DATA}")


if __name__ == "__main__":
    main()
