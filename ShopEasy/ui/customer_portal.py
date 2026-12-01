"""Customer portal: chat, orders, refunds and saved preferences."""
import streamlit as st

from app import auth, services
from ui import common

AWAITING_TEXT = "Your refund request is awaiting manager approval"


def _new_conversation(user: dict) -> None:
    """Button callback: runs before the redraw, so the new thread gets selected."""
    st.session_state["thread_id"] = auth.create_thread(user)


def chat_tab(user: dict) -> None:
    """Chat over the support graph, one saved conversation at a time."""
    if not auth.list_threads(user):
        auth.create_thread(user)
    titles = {t["thread_id"]: t["title"] for t in auth.list_threads(user)}
    if st.session_state.get("thread_id") not in titles:
        st.session_state["thread_id"] = next(iter(titles))  # newest first

    left, right = st.columns([3, 1], vertical_alignment="bottom")
    thread_id = left.selectbox("Your conversations", list(titles), format_func=titles.get,
                               key="thread_id")
    right.button("New conversation", on_click=_new_conversation, args=(user,))

    # get_chat verifies that the thread is this customer's before loading it.
    history, waiting = services.get_chat(user, thread_id)
    messages = st.container()
    with messages:
        for role, text in history:
            with st.chat_message(role):
                st.markdown(text)

    if waiting:
        st.info(AWAITING_TEXT)
        st.button("Check for update")  # any click redraws the page from the saved thread

    text = st.chat_input("Ask about an order, our policy, or a refund", disabled=waiting)
    if text:
        with messages, st.chat_message("user"):
            st.markdown(text)
        try:
            with st.spinner("Thinking..."):
                services.send_message(user, thread_id, text)
        except PermissionError:
            st.error("You do not have access to this conversation.")
        except Exception as err:  # e.g. the LLM is unreachable; keep the page usable
            st.error(f"Sorry, something went wrong. Please try again. ({type(err).__name__})")
        else:
            st.rerun()


def preferences_tab(user: dict) -> None:
    """The customer's saved preferences, each with a delete button."""
    preferences = services.my_preferences(user)
    if not preferences:
        st.write("You have no saved preferences yet.")
    for p in preferences:
        left, right = st.columns([5, 1])
        left.text(p["fact"])
        if right.button("Delete", key=f"delete_memory_{p['id']}"):
            services.delete_preference(user, p["id"])
            st.rerun()


def render(session_user: dict | None) -> None:
    """Draw the customer portal."""
    # WHY first: nothing below may run for a manager or a logged-out visitor.
    user = common.check_role(session_user, "customer")
    common.sidebar(user)
    st.title("My ShopEasy")

    chat, orders, refunds, preferences = st.tabs(
        ["Chat", "My orders", "My refunds", "My preferences"])
    with chat:
        chat_tab(user)
    with orders:
        common.table(services.my_orders(user), "You have no orders.")
    with refunds:
        common.table(services.my_refunds(user), "You have no refunds.")
    with preferences:
        preferences_tab(user)
