import streamlit as st
import mysql.connector
import hashlib

st.set_page_config(
    page_title="Login",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# ====== HILANGKAN SIDEBAR ======
st.markdown("""
<style>
[data-testid="stSidebar"] {
    display: none;
}
</style>
""", unsafe_allow_html=True)

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="",
    database="berita_similarity"
)
cur = conn.cursor(dictionary=True)

st.title("🔐 Login Sistem Deteksi Kemiripan Berita")

username = st.text_input("Username")
password = st.text_input("Password", type="password")

col1, col2 = st.columns(2)

with col1:
    if st.button("Login"):
        cur.execute(
            "SELECT * FROM users WHERE username=%s AND password=%s",
            (username, hash_pw(password))
        )
        user = cur.fetchone()

        if user:
            st.success("Login berhasil")
            st.session_state["login"] = True
            st.session_state["role"] = user["role"]
            st.session_state["username"] = user["username"]

            if user["role"] == "admin":
                st.switch_page("pages/admin_app.py")
            else:
                st.switch_page("pages/app.py")
        else:
            st.error("Username atau password salah")

with col2:
    if st.button("Register"):
        st.switch_page("pages/register.py")
