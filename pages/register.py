import streamlit as st
import mysql.connector
import hashlib
from auth import register_user

st.title("Registrasi Akun")

# fungsi hash (kalau dibutuhkan di register_user)
def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

# form input
nama = st.text_input("Nama")
username = st.text_input("Username")
password = st.text_input("Password", type="password")
role = st.selectbox("Role", ["researcher"])

if st.button("Register"):
    # buat koneksi ke database
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="berita_similarity"
    )
    cur = conn.cursor(dictionary=True)

    # cek apakah username sudah ada
    cur.execute("SELECT id FROM users WHERE username=%s", (username,))
    existing = cur.fetchone()

    if existing:
        st.error("Username sudah digunakan.")
    else:
        # pastikan register_user melakukan INSERT + commit
        register_user(nama, username, password, role)
        st.success("Registrasi berhasil,silakan login.")

    cur.close()
    conn.close()
