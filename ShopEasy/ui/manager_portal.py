"""Manager portal: approvals, refunds, orders and the audit log. No chat."""
import streamlit as st

from app import services
from ui import common


def approval_card(user: dict, refund: dict) -> None:
    """One PENDING refund with a note box and Approve / Reject buttons."""
    refund_id = refund["refund_id"]
    with st.container(border=True):
        st.subheader(f"Refund {refund_id}")
        # st.text: the customer's name and email were typed at registration.
        st.text(f"Order:    {refund['order_id']} – {refund['item']}\n"
                f"Amount:   Rs {refund['amount']:g}\n"
                f"Customer: {refund['customer_name']} ({refund['customer_email']})\n"
                f"Created:  {refund['created_at']}")
        note = st.text_input("Note (shown to the customer)", key=f"note_{refund_id}")
        left, right, _ = st.columns([1, 1, 4])
        if left.button("Approve", key=f"approve_{refund_id}", type="primary"):
            decide(user, refund_id, "approve", note)
        if right.button("Reject", key=f"reject_{refund_id}"):
            decide(user, refund_id, "reject", note)


def decide(user: dict, refund_id: int, decision: str, note: str) -> None:
    """Send one button click to services and report the result."""
    try:
        with st.spinner("Resuming the customer's conversation..."):
            result = services.decide_refund(user, refund_id, decision, note)
    except PermissionError:
        st.error("You do not have access to this action.")
    except ValueError as err:  # refused: nothing was changed
        st.error(str(err))
    except Exception as err:
        st.error(f"Something went wrong ({type(err).__name__}). The refund is still pending.")
    else:
        st.session_state["flash"] = result  # survives the rerun below
        st.rerun()


def pending_tab(user: dict) -> None:
    """Cards for every refund waiting for a decision."""
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))
    st.button("Refresh")  # customers may add requests while this page is open
    pending = services.pending_refunds(user)
    if not pending:
        st.write("No pending refunds.")
    for refund in pending:
        approval_card(user, refund)


def refunds_tab(user: dict) -> None:
    """Every refund, filtered by status."""
    status = st.selectbox("Status", ["All"] + services.REFUND_STATUSES)
    rows = services.all_refunds(user, None if status == "All" else status)
    common.table(rows, "No refunds match.")


def render(session_user: dict | None) -> None:
    """Draw the manager portal."""
    # WHY first: nothing below may run for a customer or a logged-out visitor.
    user = common.check_role(session_user, "manager")
    common.sidebar(user)
    st.title("ShopEasy manager")

    pending, refunds, orders, log = st.tabs(
        ["Pending approvals", "All refunds", "Orders", "Audit log"])
    with pending:
        pending_tab(user)
    with refunds:
        refunds_tab(user)
    with orders:
        common.table(services.all_orders(user), "No orders.")
    with log:
        common.table(services.audit_rows(user), "The audit log is empty.")
