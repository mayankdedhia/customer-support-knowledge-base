import hashlib
import time

import streamlit as st
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from src.config import staff_hash


def verify(password):
    try:
        return PasswordHasher().verify(staff_hash(), password)
    except (VerificationError, InvalidHashError):
        return False


def clear():
    st.session_state.clear()


def staff():
    configured = staff_hash()
    revision = hashlib.sha256(configured.encode()).hexdigest()
    if configured and st.session_state.get("authorized") == revision:
        return True
    st.title("Staff sign in")
    if not configured:
        st.warning(
            "Staff access is disabled. Ask the local administrator to configure a password."
        )
    else:
        with st.form("sign_in", clear_on_submit=True):
            password = st.text_input("Staff password", type="password")
            if st.form_submit_button("Sign in", type="primary"):
                if verify(password):
                    clear()
                    st.session_state.update(screen="staff", authorized=revision)
                    st.rerun()
                time.sleep(1)
                st.error("Sign-in failed.")
    st.button("Back to customer chat", on_click=clear)
    return False
