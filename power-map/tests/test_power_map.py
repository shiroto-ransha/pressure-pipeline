import copy
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(name):
    spec = importlib.util.spec_from_file_location(f"power_map_{name}", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bd = _load("build_data")
sample = _load("make_sample")


@pytest.fixture
def bundle():
    return bd.build(copy.deepcopy(sample.build()))


def total(month, mwh=1000, **shares):
    return {"plant_id": "hokkaido_total", "month": month, "shares": shares or {"coal": 1.0},
            "generation_mwh": mwh, "source_id": "src_sample"}


def test_sample_passes_validation(bundle):
    assert bd.validate(bundle) == []


def test_overall_confidence_takes_lowest():
    segs = [{"confidence": "actual"}, {"confidence": "estimated"}]
    assert bd.overall_confidence(segs) == "estimated"
    assert bd.overall_confidence(segs + [{"confidence": "undetermined"}]) == "undetermined"
    assert bd.overall_confidence([{"confidence": "actual"}]) == "actual"


def test_roll_window_adds_newest_and_drops_oldest():
    shares = [total(m) for m in sample.MONTHS]
    rolled = bd.roll_window(shares, [total("2026-11")])
    months = bd.months_of(rolled)
    assert len(months) == 12
    assert months[0] == "2025-12" and months[-1] == "2026-11"


def test_roll_window_stops_without_new_month():
    shares = [total(m) for m in sample.MONTHS]
    with pytest.raises(ValueError):
        bd.roll_window(shares, [])
    with pytest.raises(ValueError):
        bd.roll_window(shares, [total("2026-10")])


def test_color_ranking_top5_and_other():
    shares = [total("2026-01", 100, coal=0.4, hydro=0.2, lng=0.15, oil=0.1, wind=0.08,
                    solar=0.04, biomass=0.02, geothermal=0.01, nuclear=0.0)]
    cr = bd.color_ranking(shares)
    assert [g["fuels"][0] for g in cr["groups"][:5]] == ["coal", "hydro", "lng", "oil", "wind"]
    other = cr["groups"][5]
    assert other["rank"] == "other" and other["token"] == "paper"
    assert set(other["fuels"]) == {"solar", "biomass", "geothermal", "nuclear"}


def test_zero_generation_goes_to_other():
    shares = [total("2026-01", 100, coal=0.5, hydro=0.5)]
    cr = bd.color_ranking(shares)
    assert [g["fuels"] for g in cr["groups"][:-1]] == [["coal"], ["hydro"]]
    assert "nuclear" in cr["groups"][-1]["fuels"]


def test_validation_catches_bad_sum_missing_source_and_months(bundle):
    bundle["generation_shares"][0]["shares"] = {"coal": 0.5}
    bundle["power_plants"][0]["source_id"] = "src_unknown"
    bundle["generation_shares"] = [r for r in bundle["generation_shares"] if r["month"] != "2026-10"]
    errors = bd.validate(bundle)
    assert any("割合の合計" in e for e in errors)
    assert any("src_unknown" in e for e in errors)
    assert any("月数" in e for e in errors)


def test_estimated_segment_needs_logic(bundle):
    bundle["routes"][0]["segments"][1].pop("logic")
    assert any("根拠" in e for e in bd.validate(bundle))
