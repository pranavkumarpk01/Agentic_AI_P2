"""Phase 10 – Streamlit UI: customer chat and manager dashboard.

Run:  streamlit run app.py

WHY this file only draws the screen: every decision (routing, eligibility,
approval, resuming threads) stays in app/, so the CLI and the UI behave alike.
"""
import uuid

import streamlit as st

from app import audit, service, tools

VIEWS = {"Customer C001": "C001", "Customer C002": "C002", "Manager": None}


def customer_view(customer_id: str) -> None:
    """Chat window for one customer. customer_id comes from the sidebar only."""
    st.header(f"ShopEasy support – customer {customer_id}")

    # WHY one thread per customer: Streamlit reruns this script on every click,
    # so the id must live in session_state to survive a trip to the manager view,
    # and sharing one id would show one customer's chat to another.
    threads = st.session_state.setdefault("thread_ids", {})
    thread_id = threads.setdefault(customer_id, str(uuid.uuid4()))
    st.caption(f"Thread: {thread_id}")

    # chat_input stays pinned to the bottom of the page wherever it is called.
    waiting = service.is_awaiting_approval(thread_id)
    text = st.chat_input("Ask about an order, our policy, or a refund", disabled=waiting)
    if text:
        try:
            with st.spinner("Thinking..."):
                service.send_message(customer_id, thread_id, text)
        except Exception as err:  # e.g. the LLM is unreachable; keep the page usable
            st.error(f"Sorry, something went wrong. Please try again. ({type(err).__name__})")
        else:
            st.rerun()  # redraw so the input box reflects the new thread state

    for role, message in service.chat_history(thread_id):
        with st.chat_message(role):
            st.markdown(message)

    if waiting:
        st.info(service.AWAITING_TEXT)


def pending_refunds_table() -> None:
    """PENDING refunds, one row each, with Approve and Reject buttons."""
    st.subheader("Pending refunds")
    manager = st.text_input("Manager name", key="manager_name")
    note = st.text_input("Decision note (optional, shown to the customer)", key="decision_note")

    pending = tools.list_pending_refunds()
    if not pending:
        st.write("No pending refunds.")
        return

    widths = [1, 1, 2, 1, 2, 1, 1]
    titles = ["Refund", "Order", "Item", "Amount", "Customer", "", ""]
    for column, title in zip(st.columns(widths), titles):
        column.markdown(f"**{title}**")

    for r in pending:
        cols = st.columns(widths)
        cols[0].write(str(r["refund_id"]))
        cols[1].write(r["order_id"])
        cols[2].write(r["item"])
        cols[3].write(f"Rs {r['amount']:g}")
        cols[4].write(f"{r['customer_name']} ({r['customer_id']})")
        # Keys include the refund id so each row's buttons are independent.
        approve = cols[5].button("Approve", key=f"approve_{r['refund_id']}", type="primary")
        reject = cols[6].button("Reject", key=f"reject_{r['refund_id']}")
        if approve or reject:
            decide(r["refund_id"], "approve" if approve else "reject", manager, note)


def decide(refund_id: int, decision: str, manager: str, note: str) -> None:
    """Send one button click to the service and report what happened."""
    try:
        with st.spinner("Resuming the customer's conversation..."):
            summary = service.decide_pending_refund(refund_id, decision, manager, note)
    except ValueError as err:  # refused: nothing was changed
        st.error(str(err))
    except Exception as err:  # failed part-way: the decision may already be saved
        st.error(f"Something went wrong ({type(err).__name__}). Check the audit log to see "
                 "whether the decision was saved.")
    else:
        # Kept in session_state because the rerun below would erase a direct message.
        st.session_state["flash"] = summary
        st.rerun()  # drop the decided row and refresh the audit log


def manager_view() -> None:
    """Manager dashboard: pending refunds and the latest audit rows."""
    st.header("ShopEasy manager")
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))
    pending_refunds_table()

    st.subheader("Latest 20 audit log rows")
    rows = audit.latest(20)
    if rows:
        st.dataframe(rows, hide_index=True)
    else:
        st.write("The audit log is empty.")


def main() -> None:
    """Sidebar picks who is using the app."""
    st.set_page_config(page_title="ShopEasy Support", layout="wide")
    view = st.sidebar.radio("View as", list(VIEWS))
    customer_id = VIEWS[view]
    if customer_id:
        customer_view(customer_id)
    else:
        manager_view()


main()
