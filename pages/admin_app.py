import streamlit as st
from sqlalchemy import create_engine, text
import scraper
import pandas as pd
import re

# NLP
import nltk
from nltk.corpus import stopwords
from nltk.tokenize import RegexpTokenizer
from nltk.stem import WordNetLemmatizer
from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

# proteksi login
if "login" not in st.session_state or not st.session_state["login"]:
    st.error("Silakan login terlebih dahulu.")
    st.stop()

# hanya role researcher yang boleh masuk
if st.session_state.get("role") != "admin":
    st.error("Akses ditolak. Halaman ini hanya untuk Admin.")
    if st.button("Kembali ke halaman login"):
        st.session_state.clear()
        st.switch_page("login.py")
    st.stop()

st.set_page_config(page_title="Dashboard Admin", layout="wide")

engine = create_engine("mysql+pymysql://root:@localhost/berita_similarity")

# -----------------------
# CONFIG
# -----------------------
DB_USER = "root"
DB_NAME = "berita_similarity"


# -----------------------
# PREPROCESS FUNCTIONS
# -----------------------
tokenizer = RegexpTokenizer(r'\w+')
factory = StemmerFactory()
stemmer = factory.create_stemmer()
lemmatizer = WordNetLemmatizer()
stop_id = set(stopwords.words("indonesian"))
stop_en = set(stopwords.words("english"))

def preprocess_indonesia(text):
    if not isinstance(text, str):
        return ""
    text = text.lower()
    text = re.sub(r'[^\w\s]', ' ', text)
    toks = tokenizer.tokenize(text)
    toks = [t for t in toks if t not in stop_id]
    toks = [stemmer.stem(t) for t in toks]
    return " ".join(toks)

def preprocess_english(text):
    if not isinstance(text, str):
        return ""
    text = text.lower()
    text = re.sub(r'[^\w\s]', ' ', text)
    toks = tokenizer.tokenize(text)
    toks = [t for t in toks if t not in stop_en]
    toks = [lemmatizer.lemmatize(t) for t in toks]
    return " ".join(toks)

@st.cache_data(ttl=300)
def load_all_data():
    query = "SELECT id, bahasa, sumber, url, judul, isi, tanggal, scraped_at, semantic_isi FROM berita"
    df = pd.read_sql(query, engine)
    return df

def update_semantic_for_row(row_id, semantic):
    # update semantic_isi for one row
    sql = text("UPDATE berita SET semantic_isi = :s WHERE id = :id")
    with engine.begin() as conn:
        conn.execute(sql, {"s": semantic, "id": int(row_id)})

# ===================== SIDEBAR MENU (BUKAN DROPDOWN) =====================
with st.sidebar:
    df_all = load_all_data()
    st.header("Menu")

    # Gunakan session_state untuk ingat menu aktif
    if "menu" not in st.session_state:
        st.session_state["menu"] = "Data Berita"

    if st.button("📊 Data Berita"):
        st.session_state["menu"] = "Data Berita"

    if st.button("➕ Tambah Berita"):
        st.session_state["menu"] = "Tambah Berita"

    if st.button("🕸️ Jalankan Scraping"):
        st.session_state["menu"] = "Jalankan Scraping"

    if st.button("📖 Update Semantic"):
        st.session_state["menu"] = "Update Semantic"

    if st.button("❓ Petunjuk"):
        st.session_state["menu"] = "Petunjuk"

menu = st.session_state["menu"]

# ===================== KONTEN HALAMAN =====================
st.title("Dashboard Admin")

# ========== DATA BERITA ==========
if menu == "Data Berita":
    st.subheader("📊 Data Berita")
    df = pd.read_sql("SELECT * FROM berita", engine)
    st.dataframe(df, use_container_width=True)

# ========== TAMBAH BERITA ==========
elif menu == "Tambah Berita":
    st.subheader("➕ Tambah Berita")
    judul = st.text_input("Judul")
    isi = st.text_area("Isi Berita", height=200)
    bahasa = st.selectbox("Bahasa", ["id", "en"])

    if st.button("Simpan"):
        if not judul or not isi:
            st.error("Judul dan isi tidak boleh kosong")
        else:
            with engine.begin() as conn:
                conn.execute(
                    text("""
                        INSERT INTO berita (bahasa, judul, isi)
                        VALUES (:b, :j, :i)
                    """),
                    {"b": bahasa, "j": judul, "i": isi},
                )
            st.success("Berita Tersimpan")

# ========== SCRAPING ==========
elif menu == "Jalankan Scraping":
    st.subheader("🕸️ Jalankan Scraping")
    st.write("Klik tombol di bawah untuk memulai proses scraping berita.")
    if st.button("Mulai Scraping"):
        try:
            scraper.run_all()
            st.success("Scraping selesai")
        except Exception as e:
            st.error(f"Terjadi kesalahan saat scraping: {e}")


# ========== UPDATE SEMANTIC ==========
elif menu == "Update Semantic":
    st.subheader("📖 Update Semantic")
    with st.expander("Periksa & update semantic_isi"):
        missing = df_all[df_all['semantic_isi'].isnull() | (df_all['semantic_isi'].str.strip() == "")]
        st.write(f"Ada {len(missing)} artikel tanpa semantic_isi.")
        if st.button("Update semantic_isi untuk missing"):
            st.info("Memproses update... tunggu sampai selesai.")
            for idx, r in missing.iterrows():
                s = preprocess_indonesia(r['isi']) if r['bahasa']=='id' else preprocess_english(r['isi'])
                update_semantic_for_row(r['id'], s)
            st.success("Update semantic_isi selesai. Reloading data...")
            st.rerun()


# ========== PETUNJUK ==========
elif menu == "Petunjuk":
    st.subheader("❓Petunjuk")
    st.markdown("""
    **Aplikasi Deteksi Kemiripan Berita**
    - DB: {db}
    - User: {user}
    - Gunakan scheduler untuk scraping berkala (populate_db.py, semantic_update.py)
    
    **Catatan penggunaan**:
    - Pastikan kolom `semantic_isi` terisi untuk performa lebih baik (opsi update ada di menu Cek Similaritas).
    - Hormati robots.txt & Terms of Service saat scraping.
    """.format(db=DB_NAME, user=DB_USER))
