"""Tests for committed Mg-24 USDB m-scheme interaction data (#458)."""

import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_mg24_usdb_data_provenance_and_shape():
    path = ROOT / "suite" / "hamiltonians" / "mg24-usdb-24m.json"
    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["n_modes"] == 24
    assert data["units"] == "MeV"
    assert len(data["single_particle_energies"]) == 24
    assert len(data["two_body_elements"]) == 4858
    src = data["source"]
    assert src["sha256"] == "8b880547df3374c95e76693e93d7cb553836e4518647f9fc0adc84e0c3ada27e"
    assert src["license"] == "MIT"
    assert "SotaYoshida" in src["copyright"]
    assert "10.1103/PhysRevC.74.034315" in src["citation"]
