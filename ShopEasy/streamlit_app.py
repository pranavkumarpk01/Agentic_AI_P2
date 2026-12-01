"""Phase 11 – ShopEasy web app: login, registration and role routing.

Run:  streamlit run streamlit_app.py
"""
import streamlit as st

from app import auth
from ui import customer_portal, manager_portal


@st.cache_resource
def setup() -> None:
    """Once per server start: create missing databases and demo accounts."""
    auth.first_start_setup()


def sign_in_form() -> None:
    """One login form for everyone; the account's role decides what opens."""
    with st.form("login"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", type="primary")
    if submitted:
        # The attempts dict lives in this browser session; auth applies the lockout.
        attempts = st.session_state.setdefault("login_attempts", {})
        user, error = auth.login(email, password, attempts)
        if error:
            st.error(error)
        else:
            st.session_state.clear()  # start the new session from a clean slate
            st.session_state["user"] = user
            st.rerun()

    with st.expander("Demo accounts"):
        st.table([{"email": email, "role": role,
                   "password": auth.MANAGER_PASSWORD if role == "manager" else auth.CUSTOMER_PASSWORD}
                  for email, _, role, _ in auth.SEED_ACCOUNTS])


def register_form() -> None:
    """Customer sign-up. There is deliberately no role field."""
    with st.form("register"):
        name = st.text_input("Name")
        email = st.text_input("Email", key="register_email")
        password = st.text_input("Password", type="password", key="register_password",
                                 help=f"At least {auth.MIN_PASSWORD_LENGTH} characters")
        confirm = st.text_input("Confirm password", type="password")
        submitted = st.form_submit_button("Create account")
    if submitted:
        try:
            auth.register(name, email, password, confirm)
        except ValueError as err:
            st.error(str(err))
        else:
            st.success("Account created. You can now sign in.")


def main() -> None:
    """Show login/register, or the portal that matches the user's role."""
    st.set_page_config(page_title="ShopEasy", layout="wide")
    setup()
    user = st.session_state.get("user")  # the ONLY source of identity (never the URL)
    if user is None:
        st.title("ShopEasy")
        sign_in, sign_up = st.tabs(["Sign in", "Register"])
        with sign_in:
            sign_in_form()
        with sign_up:
            register_form()
    elif user["role"] == "manager":
        manager_portal.render(user)
    else:
        customer_portal.render(user)  # checks the role itself before drawing


main()
