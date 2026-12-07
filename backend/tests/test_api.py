"""Testes de ponta a ponta da API (jobs em modo inline, banco e arquivos em pasta temporária)."""

import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from glitch_core.samples import synthetic_glitch, to_uint8


@pytest.fixture(scope="module")
def client(tmp_path_factory, monkeypatch_module):
    data = tmp_path_factory.mktemp("data")
    monkeypatch_module.setenv("GLITCH_DATA_DIR", str(data))
    monkeypatch_module.setenv("GLITCH_JOB_MODE", "inline")
    monkeypatch_module.setenv("GLITCH_FRONTEND_DIST", str(data / "no-dist"))
    from glitch_api.config import get_settings
    from glitch_api.db import get_engine

    get_settings.cache_clear()
    get_engine.cache_clear()
    from glitch_api.main import app

    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


def png_bytes(seed: int) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(to_uint8(synthetic_glitch(seed=seed, size=(96, 128)))).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture(scope="module")
def uploaded(client):
    col = client.post("/api/collections", json={"name": "Teste"}).json()
    r = client.post(
        "/api/images",
        files=[("files", ("a.png", png_bytes(1), "image/png")), ("files", ("b.png", png_bytes(2), "image/png"))],
        data={"process_category": "manipulado", "author": "Fulano", "collection_id": str(col["id"])},
    )
    assert r.status_code == 201, r.text
    return col, r.json()


def test_meta_exposes_schema_and_metrics(client):
    m = client.get("/api/meta").json()
    assert m["metrics"] and "databend" in m["operation_defaults"]
    assert "$defs" in m["generator_schema"]


def test_upload_requires_category(client):
    r = client.post("/api/images", files=[("files", ("x.png", png_bytes(9), "image/png"))], data={"process_category": "xyz"})
    assert r.status_code == 422


def test_upload_rejects_non_image(client):
    r = client.post("/api/images", files=[("files", ("x.png", b"nada", "image/png"))], data={"process_category": "manipulado"})
    assert r.status_code == 422


def test_upload_analyzes_and_dedups(client, uploaded):
    col, res = uploaded
    assert len(res["images"]) == 2
    job = client.get(f"/api/jobs/{res['job_id']}").json()
    assert job["status"] == "done", job
    img_id = res["images"][0]["id"]
    detail = client.get(f"/api/images/{img_id}").json()
    assert detail["author"] == "Fulano" and detail["metrics"]["vertex_index"] > 0
    again = client.post("/api/images", files=[("files", ("a.png", png_bytes(1), "image/png"))],
                        data={"process_category": "manipulado"}).json()
    assert again["images"] == [] and again["existing"] == [img_id]
    cols = client.get("/api/collections").json()
    assert cols[0]["image_count"] == 2


def test_analysis_and_artifacts(client, uploaded):
    img_id = uploaded[1]["images"][0]["id"]
    a = client.get(f"/api/images/{img_id}/analysis").json()
    assert {"chromatic", "spatial", "structural", "statistical"} <= set(a["features"])
    for url in a["artifacts"].values():
        assert client.get(url).status_code == 200
    assert client.get(f"/api/analyses/{a['id']}/artifacts/..%2F..%2Fglitch.db").status_code == 404
    assert client.get(f"/api/images/{img_id}/thumb").status_code == 200


def test_generate_records_params_and_is_reproducible(client, uploaded):
    src = uploaded[1]["images"][0]["id"]
    body = {"source_image_id": src, "params": {"seed": 4, "operations": [{"op": "databend", "corruptions": 8}]}}
    j1 = client.post("/api/generate", json=body).json()
    assert j1["status"] == "done", j1
    r1 = j1["result"]
    gen = client.get(f"/api/images/{r1['image_id']}").json()
    assert gen["origin"] == "generated" and gen["process_category"] == "operacional"
    assert gen["generation"]["params"]["seed"] == 4 and gen["generation"]["source_image_id"] == src
    j2 = client.post("/api/generate", json=body).json()
    assert j2["result"]["image_id"] == r1["image_id"] and j2["result"]["reused"]


def test_sweep_returns_metric_series(client, uploaded):
    src = uploaded[1]["images"][1]["id"]
    body = {
        "source_image_id": src,
        "params": {"seed": 0, "operations": [{"op": "block_shift", "amount": 0.0, "block_size": 8, "color_fraction": 1.0}]},
        "op_index": 0, "field": "amount", "values": [0.0, 0.4, 0.8],
    }
    job = client.post("/api/sweep", json=body).json()
    assert job["status"] == "done", job
    pts = job["result"]["points"]
    assert [p["value"] for p in pts] == [0.0, 0.4, 0.8]
    comps = [p["metrics"]["components"] for p in pts]
    assert comps[0] < comps[2]
    # imagens de varredura não aparecem na galeria padrão
    listed = {i["id"] for i in client.get("/api/images").json()}
    assert not ({p["image_id"] for p in pts} - {pts[0]["image_id"]}) & listed


def test_sweep_validates_field(client, uploaded):
    src = uploaded[1]["images"][1]["id"]
    body = {"source_image_id": src, "params": {"operations": [{"op": "noise"}]}, "op_index": 0, "field": "block_size", "values": [1, 2]}
    assert client.post("/api/sweep", json=body).status_code == 422


def test_patch_export_and_delete(client, uploaded):
    img_id = uploaded[1]["images"][1]["id"]
    r = client.patch(f"/api/images/{img_id}", json={"year": 2021, "is_reference_holdout": True}).json()
    assert r["year"] == 2021 and r["is_reference_holdout"]
    csv_text = client.get("/api/export/metrics.csv").text
    assert "vertex_index" in csv_text.splitlines()[0]
    assert client.delete(f"/api/images/{img_id}").status_code == 204
    assert client.get(f"/api/images/{img_id}").status_code == 404
