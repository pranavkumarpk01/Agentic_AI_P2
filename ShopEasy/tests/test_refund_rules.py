"""Tests for the refund business rules in app/tools.py.

These rules are plain Python (no LLM), so they can be tested quickly and for
free in the CI pipeline, without a Gemini API key.

Seed data (app/db.py):
    101 C001 Phone cover        450  DELIVERED 2 days ago   -> auto refund
    102 C001 Bluetooth speaker 2500  DELIVERED 3 days ago   -> needs manager
    103 C001 Desk lamp          799  SHIPPED                -> not eligible
    104 C001 Backpack          1299  DELIVERED 20 days ago  -> window closed
    201 C002 Headphones        1800  DELIVERED 1 day ago    -> Ravi's order
"""
import pytest

from app import tools


def test_customer_sees_only_own_orders():
    order_ids = [o["order_id"] for o in tools.list_my_orders("C001")]
    assert order_ids == ["101", "102", "103", "104"]


def test_other_customers_order_is_hidden():
    assert tools.get_order("C001", "201") is None


def test_small_refund_is_automatic():
    result = tools.check_refund_eligibility("C001", "101")
    assert result["eligible"] is True
    assert result["route"] == "auto"
    assert result["amount"] == 450


def test_large_refund_needs_manager():
    result = tools.check_refund_eligibility("C001", "102")
    assert result["eligible"] is True
    assert result["route"] == "needs_approval"


def test_undelivered_order_is_not_eligible():
    assert tools.check_refund_eligibility("C001", "103")["eligible"] is False


def test_old_delivery_is_not_eligible():
    result = tools.check_refund_eligibility("C001", "104")
    assert result["eligible"] is False
    assert "window" in result["reason"]


def test_cannot_refund_someone_elses_order():
    result = tools.check_refund_eligibility("C001", "201")
    assert result["eligible"] is False
    assert result["amount"] == 0.0  # leaks nothing about Ravi's order


def test_auto_refund_is_created_once():
    tools.create_refund("C001", "101", "APPROVED_AUTO", "thread-1")
    with pytest.raises(ValueError, match="already exists"):
        tools.create_refund("C001", "101", "APPROVED_AUTO", "thread-2")


def test_large_refund_cannot_self_approve():
    with pytest.raises(ValueError, match="does not match"):
        tools.create_refund("C001", "102", "APPROVED_AUTO", "thread-1")


def test_manager_approves_pending_refund():
    tools.create_refund("C001", "102", "PENDING", "thread-1")
    assert [r["order_id"] for r in tools.list_pending_refunds()] == ["102"]

    tools.decide_refund("C001", "102", "approve", manager="Priya")

    assert tools.get_refund("C001", "102")["status"] == "APPROVED"
    assert tools.list_pending_refunds() == []
