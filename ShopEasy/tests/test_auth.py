"""Tests for password handling in app/auth.py (no database, no LLM)."""
from app import auth


def test_password_is_not_stored_in_plain_text():
    stored = auth.hash_password("Secret@123")
    assert "Secret@123" not in stored


def test_correct_password_is_accepted():
    stored = auth.hash_password("Secret@123")
    assert auth.verify_password("Secret@123", stored) is True


def test_wrong_password_is_rejected():
    stored = auth.hash_password("Secret@123")
    assert auth.verify_password("wrong-password", stored) is False


def test_email_is_normalized():
    assert auth.normalize_email("  Asha@ShopEasy.TEST ") == "asha@shopeasy.test"
