import hashlib
from sqlalchemy import text
from sqlalchemy import create_engine

engine = create_engine("mysql+pymysql://root:@localhost/berita_similarity")

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def login_user(username, password):
    h = hash_password(password)
    with engine.connect() as conn:
        q = text("SELECT * FROM users WHERE username=:u AND password=:p")
        r = conn.execute(q, {"u": username, "p": h}).fetchone()
        return r

def register_user(nama, username, password, role):
    h = hash_password(password)
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO users (nama, username, password, role)
            VALUES (:n, :u, :p, :r)
        """), {"n": nama, "u": username, "p": h, "r": role})
