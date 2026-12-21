import streamlit as st


def style():
    st.html("""<style>
 .stApp {background:#f5f8fc;color:#172b4d;font-family:"Source Sans 3","Source Sans Pro",sans-serif}
 .stMainBlockContainer {padding-top:3rem; padding-bottom:5rem}
 .st-key-chat {max-width:790px;margin:auto}
 .st-key-reader, [data-testid="stChatMessage"] {background:white;padding:1.25rem;border:1px solid #d9e4f1;border-radius:14px}
 .st-key-reader {line-height:1.6}
 [data-testid="stChatMessage"] {margin-bottom:.6rem}
 [class*="st-key-result_"] button p {text-align:left; width:100%}
 [class*="st-key-result_selected"] button {background:#ebf3ff;border-color:#2563eb;color:#183d80}
 .st-key-chat h1 {font-size:clamp(1.8rem,4vw,2.65rem);letter-spacing:-.035em}
 .st-key-chat h3 {font-weight:500}
 button:focus-visible {outline:3px solid #2563eb!important}
 </style>""")
