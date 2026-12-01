"""Pieces shared by the customer and manager portals."""
import streamlit as st

from app import auth


def check_role(user: dict | None, role: str) -> dict:
    """Stop the page unless the logged-in user has this role.

    WHY this in addition to the checks inside app/: a wrong-role visitor should
    see nothing at all. The functions in app/ still check again by themselves.
    """
    try:
        return auth.require_role(user, role)
    except PermissionError:
        st.error("You do not have access to this page.")
        st.stop()


def sidebar(user: dict) -> None:
    """Show who is logged in, with a role badge and a logout button."""
    with st.sidebar:
        # st.text, not markdown: the name was typed by a person.
        st.text(user["name"])
        st.text(user["email"])
        st.badge(user["role"].upper(), color="blue" if user["role"] == "customer" else "orange")
        if st.button("Log out"):
            auth.logout(user)
            # WHY clear everything: the next person on this browser must not
            # inherit the chat selection, notes or messages.
            st.session_state.clear()
            st.rerun()


def table(rows: list[dict], empty_text: str) -> None:
    """Show rows as a read-only table, or a friendly message when there are none."""
    if rows:
        st.dataframe(rows, hide_index=True)
    else:
        st.write(empty_text)
