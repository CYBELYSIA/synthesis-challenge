"""Tests for baseline provenance metadata distinguishing published methods from tuned combinations (#525)."""

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "site"))

import site_data  # noqa: E402
import site_pages  # noqa: E402


def test_every_baseline_has_valid_provenance_class():
    suite = json.loads((ROOT / "suite" / "suite.json").read_text(encoding="utf-8"))
    prov = site_data.load_baseline_provenance()
    baselines = set(suite["baselines"])
    missing = sorted(baselines - set(prov))
    extra = sorted(set(prov) - baselines)
    assert not missing, f"Baselines missing from site/baseline_provenance.json: {missing}"
    assert not extra, f"Unknown baselines in site/baseline_provenance.json: {extra}"
    for bid, meta in prov.items():
        assert isinstance(meta, dict), bid
        assert meta.get("class") in site_data.BASELINE_CLASSES, (bid, meta)


def test_baseline_class_chip_renders_only_for_baselines():
    assert "published method" in site_pages.baseline_class_chip(
        {"baseline": True, "baseline_class": "published_single_paper"}
    )
    assert "tuned baseline" in site_pages.baseline_class_chip(
        {"baseline": True, "baseline_class": "tuned_combination"}
    )
    assert site_pages.baseline_class_chip({"baseline": False, "baseline_class": "published_single_paper"}) == ""
    assert site_pages.baseline_class_chip({"baseline": True, "baseline_class": None}) == ""
