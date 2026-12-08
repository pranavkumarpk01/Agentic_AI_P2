"""Shared test setup.

WHY: the tests must never touch your real data/shop.db. Each test gets a fresh,
empty temporary folder and a freshly seeded shop database inside it.
"""
import pytest

from app import db


@pytest.fixture(autouse=True)
def fresh_shop_db(tmp_path, monkeypatch):
    """Point shop.db at a temp folder, then seed it with the demo orders."""
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "shop.db")
    db.init_db()
    yield
