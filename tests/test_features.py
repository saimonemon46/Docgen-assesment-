import json
import shutil
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient

from app import db
from app.main import app


def _setup_client(tmp_path, monkeypatch, use_legacy=False):
    db_file = tmp_path / "test.db"
    if use_legacy:
        shutil.copy("sample_data/legacy_documents.db", db_file)
    monkeypatch.setattr(db, "DB_PATH", db_file)
    db.init_db()
    return TestClient(app)


def test_generate_with_reference_currency_and_xml_chars(tmp_path, monkeypatch):
    client = _setup_client(tmp_path, monkeypatch)
    payload = {
        "applicant_name": "A & B <Test>",
        "address": "Dhaka",
        "application_date": "2026-12-02",
        "reference_number": "YASS-2026-0142",
        "currency": "USD",
        "items": [{"description": "Fee & Tax", "amount": 15.5}],
    }
    res = client.post("/generate", json=payload)
    assert res.status_code == 200
    out_path = Path(res.json()["file_path"])
    try:
        doc = Document(out_path)
        texts = [p.text for p in doc.paragraphs]
        assert "Applicant Name: A & B <Test>" in texts
        assert "Reference No: YASS-2026-0142" in texts
        assert "USD 15.50" in doc.tables[0].rows[1].cells[1].text
    finally:
        out_path.unlink(missing_ok=True)


def test_validation_returns_422_for_invalid_payloads(tmp_path, monkeypatch):
    client = _setup_client(tmp_path, monkeypatch)
    invalid = json.loads(Path("sample_data/request_invalid.json").read_text())
    assert client.post("/generate", json=invalid).status_code == 422

    empty_items = {"applicant_name": "Rahim", "application_date": "2026-12-01", "items": []}
    assert client.post("/generate", json=empty_items).status_code == 422

    future_date = {
        "applicant_name": "Rahim",
        "application_date": "2099-01-01",
        "items": [{"description": "Fee", "amount": 100}],
    }
    assert client.post("/generate", json=future_date).status_code == 422


def test_legacy_migration_and_monthly_report(tmp_path, monkeypatch):
    client = _setup_client(tmp_path, monkeypatch, use_legacy=True)
    res = client.get("/reports/monthly?year=2026")
    assert res.status_code == 200
    assert res.json() == [
        {"month": "2026-10", "document_count": 2, "total_amount": 5800.5},
        {"month": "2026-11", "document_count": 3, "total_amount": 5100.3},
        {"month": "2026-12", "document_count": 1, "total_amount": 3200.0},
    ]


def test_download_endpoint_and_404s(tmp_path, monkeypatch):
    client = _setup_client(tmp_path, monkeypatch)
    assert client.get("/documents/9999/download").status_code == 404

    payload = json.loads(Path("sample_data/request_basic.json").read_text())
    res = client.post("/generate", json=payload)
    doc_id = res.json()["id"]
    out_path = Path(res.json()["file_path"])
    try:
        dl = client.get(f"/documents/{doc_id}/download")
        assert dl.status_code == 200
        assert "officedocument.wordprocessingml.document" in dl.headers["content-type"]
    finally:
        out_path.unlink(missing_ok=True)

    # Missing file on disk -> 404
    assert client.get(f"/documents/{doc_id}/download").status_code == 404
