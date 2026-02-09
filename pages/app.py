# app.py
import streamlit as st
import pandas as pd
import numpy as np
import re
import matplotlib.pyplot as plt
import networkx as nx
from io import BytesIO
from datetime import datetime
from sqlalchemy import create_engine, text
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# NLP
import nltk
from nltk.corpus import stopwords
from nltk.tokenize import RegexpTokenizer
from nltk.stem import WordNetLemmatizer
from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

if "login" not in st.session_state or not st.session_state["login"]:
    st.error("Silakan login terlebih dahulu.")
    st.stop()

if st.session_state.get("role") != "researcher":
    st.error("Akses ditolak. Halaman ini hanya untuk user.")
    if st.button("Kembali ke halaman login"):
        st.session_state.clear()
        st.switch_page("login.py")
    st.stop()



# -----------------------
# CONFIG
# -----------------------
st.set_page_config(page_title="Deteksi Kemiripan Berita", layout="wide")
DB_USER = "root"
DB_PASS = ""         # kosong sesuai info
DB_HOST = "localhost"
DB_NAME = "berita_similarity"
DB_URI = f"mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}/{DB_NAME}"

# -----------------------
# ENSURE NLTK RESOURCES (run once if missing)
# -----------------------
with st.spinner("Memeriksa resource NLTK..."):
    try:
        nltk.data.find("corpora/stopwords")
    except:
        nltk.download("stopwords")
    try:
        nltk.data.find("corpora/wordnet")
    except:
        nltk.download("wordnet")
    try:
        nltk.data.find("tokenizers/punkt")
    except:
        nltk.download("punkt")

# -----------------------
# DB ENGINE
# -----------------------
engine = create_engine(DB_URI, pool_pre_ping=True)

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

def preprocess_user(text, bahasa):
    return preprocess_indonesia(text) if bahasa == 'id' else preprocess_english(text)

# -----------------------
# UTIL: load data (cached)
# -----------------------
@st.cache_data(ttl=300)
def load_all_data():
    query = "SELECT id, bahasa, sumber, url, judul, isi, tanggal, scraped_at, semantic_isi FROM berita"
    df = pd.read_sql(query, engine)
    return df

# -----------------------
# UI: sidebar navigation
# -----------------------

with st.sidebar:
    st.header("Menu")

    # Gunakan session_state untuk ingat menu aktif
    if "menu" not in st.session_state:
        st.session_state["menu"] = "Dashboard"

    if st.button("🏠 Dashboard"):
        st.session_state["menu"] = "Dashboard"

    if st.button("📝 Cek Similaritas"):
        st.session_state["menu"] = "Cek Similaritas"

    if st.button("📊 Data Berita"):
        st.session_state["menu"] = "Data Berita"

    if st.button("📈 CLD & Evaluasi"):
        st.session_state["menu"] = "CLD & Evaluasi"

    if st.button("❓ About"):
        st.session_state["menu"] = "About"

# menu = st.sidebar.radio("Menu", ["Dashboard", "Cek Similaritas", "Data Berita", "CLD & Evaluasi", "About"])
menu = st.session_state["menu"]
# -----------------------
# PAGE: Dashboard
# -----------------------
if menu == "Dashboard":
    st.title("🏠 Dashboard Sistem Deteksi Kemiripan Berita")
    df_all = load_all_data()
    df_id = df_all[df_all['bahasa'] == 'id']
    df_en = df_all[df_all['bahasa'] == 'en']

    c1, c2, c3 = st.columns(3)
    c1.metric("Total Berita (ID)", len(df_id))
    c2.metric("Total Berita (EN)", len(df_en))
    c3.metric("Total All", len(df_all))

    st.markdown("### Distribusi Bahasa")
    st.bar_chart(pd.Series([len(df_id), len(df_en)], index=["Indonesia", "English"]))

    st.markdown("### Panjang Artikel (rata-rata kata)")
    avg_len = df_all['isi'].dropna().apply(lambda x: len(str(x).split())).groupby(df_all['bahasa']).mean()
    st.bar_chart(avg_len)

    st.markdown("### Tren Penambahan Artikel (per hari)")
    if 'tanggal' in df_all.columns:
        try:
            df_all['tanggal'] = pd.to_datetime(df_all['tanggal'], errors='coerce')
            trend = df_all.dropna(subset=['tanggal']).groupby(df_all['tanggal'].dt.date).size()
            st.line_chart(trend)
        except Exception:
            st.info("Data tanggal tidak lengkap untuk tren.")

    st.markdown("### Ringkasan")
    st.write("Contoh 5 artikel terbaru:")
    st.dataframe(df_all.sort_values('scraped_at', ascending=False).head(5)[['id','bahasa','sumber','judul','tanggal','scraped_at']])

# -----------------------
# PAGE: Cek Similaritas
# -----------------------
elif menu == "Cek Similaritas":
    st.title("🔍 Cek Similaritas Berita")
    df_all = load_all_data()

    bahasa_label = st.selectbox("Pilih Bahasa", ["Indonesia", "English"])
    bahasa = 'id' if bahasa_label == "Indonesia" else 'en'
    text_input = st.text_area("Masukkan teks berita yang ingin diperiksa", height=220)
    threshold = st.slider("Threshold Duplikasi (≥)", 0.50, 0.95, 0.75, 0.01)
    top_n = st.number_input("Tampilkan Top N", min_value=1, max_value=50, value=5, step=1)
    run_btn = st.button("Proses Similaritas")

    

    if run_btn:
        if not text_input.strip():
            st.warning("Teks berita harus diisi.")
        else:
            st.info("Memproses similarity — ini bisa memakan waktu tergantung ukuran database.")
            df_lang = df_all[df_all['bahasa'] == bahasa].reset_index(drop=True)
            if df_lang.empty:
                st.warning("Tidak ada artikel di database untuk bahasa yang dipilih.")
            else:
                # ensure semantic column present; if missing, preprocess on the fly for DB rows
                corpus_db = df_lang['semantic_isi'].fillna("").tolist()
                # if any semantic_isi empty, fallback to preprocessing isi
                for i, s in enumerate(corpus_db):
                    if not s or str(s).strip()=="":
                        corpus_db[i] = preprocess_indonesia(df_lang.loc[i,'isi']) if bahasa=='id' else preprocess_english(df_lang.loc[i,'isi'])

                # preprocess user input
                user_sem = preprocess_user(text_input, bahasa)
                corpus = corpus_db + [user_sem]

                # tfidf + cosine
                vectorizer = TfidfVectorizer()
                tfidf = vectorizer.fit_transform(corpus)
                sims = cosine_similarity(tfidf[-1], tfidf[:-1])[0]

                df_lang['similarity'] = sims
                top = df_lang.sort_values('similarity', ascending=False).head(top_n).copy()
                
                # simpan ke session untuk CLD
                # ===== SIMPAN KE SESSION UNTUK CLD =====
                st.session_state["last_similarity_top"] = top.copy()
                st.session_state["last_similarity_language"] = bahasa


                max_sim = top.iloc[0]['similarity']
                status = "DUPLIKAT" if max_sim >= threshold else "TIDAK DUPLIKAT"

                st.success(f"Status: {status} | Max: {max_sim:.3f}")

                # st.session_state["last_similarity_top"] = top
                # st.session_state["last_similarity_language"] = bahasa


                # max_sim = top['similarity'].iloc[0] if not top.empty else 0.0
                # status = "DUPLIKAT" if max_sim >= threshold else ("MIRIP" if max_sim >= 0.40 else "TIDAK")
                # st.markdown(f"**Status:** {status} — Max similarity: **{max_sim:.4f}**")

                st.subheader("Top Results")
                # st.dataframe(top[['id','judul','sumber','tanggal','similarity']])
                st.dataframe(top[['judul','sumber','similarity']])

                # bar chart
                fig, ax = plt.subplots(figsize=(8, max(3, top_n*0.6)))
                ax.barh(top['judul'].astype(str), top['similarity'])
                ax.invert_yaxis()
                ax.set_xlabel("Similarity")
                ax.set_xlim(0,1)
                st.pyplot(fig)

                # Download CSV
                csv = top.to_csv(index=False).encode('utf-8')
                st.download_button("Download hasil (CSV)", csv, file_name=f"hasil_similarity_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv", mime="text/csv")

                # Save plot to PNG and allow download
                buf = BytesIO()
                fig.savefig(buf, format="png", bbox_inches='tight')
                buf.seek(0)
                st.download_button("Download grafik (PNG)", data=buf, file_name=f"grafik_similarity_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png", mime="image/png")

                # Save top results to hasil_similarity table
                with engine.begin() as conn:
                    for _, row in top.iterrows():
                        jud = str(row['judul'])[:255]
                        simv = float(row['similarity'])
                        status_row = "Duplikat" if simv >= threshold else ("Mirip" if simv >= 0.40 else "Tidak")
                        conn.execute(text(
                            "INSERT INTO hasil_similarity (bahasa, judul_pembanding, similarity, status) VALUES (:b, :j, :s, :st)"
                        ), {"b": bahasa, "j": jud, "s": simv, "st": status_row})
                st.success("Top results tersimpan ke tabel hasil_similarity.")

# -----------------------
# PAGE: Data Berita
# -----------------------
elif menu == "Data Berita":
    st.title("🗂 Data Berita (Explorer)")
    df_all = load_all_data()
    pilihan = st.selectbox("Filter Bahasa", ["Semua", "Indonesia", "English"])
    if pilihan == "Semua":
        df_view = df_all
    elif pilihan == "Indonesia":
        df_view = df_all[df_all['bahasa']=='id']
    else:
        df_view = df_all[df_all['bahasa']=='en']

    st.write(f"Menampilkan {len(df_view)} artikel.")
    st.dataframe(df_view[['id','bahasa','sumber','judul','tanggal','scraped_at']].sort_values('scraped_at', ascending=False), height=450)

    csv_all = df_view.to_csv(index=False).encode('utf-8')
    st.download_button("Download dataset (CSV)", csv_all, file_name="dataset_berita.csv", mime="text/csv")

# -----------------------
# PAGE: CLD & Evaluasi
# -----------------------
elif menu == "CLD & Evaluasi":
    st.title("🔁 CLD & Evaluasi (Graph Similarity dari Input User Terakhir)")

    if "last_similarity_top" not in st.session_state:
        st.warning("Silakan lakukan proses di menu *Cek Similaritas* terlebih dahulu.")
        st.stop()

    df_top = st.session_state["last_similarity_top"].copy()
    bahasa = st.session_state["last_similarity_language"]

    threshold_cld = st.slider("Edge threshold (similarity ≥)", 0.50, 0.95, 0.70, 0.01)

    st.write(f"Menampilkan CLD dari **{len(df_top)} artikel hasil Top-N similarity user**.")

    texts = df_top['semantic_isi'].fillna("").tolist()

    # fallback preprocessing jika semantic kosong
    for i, t in enumerate(texts):
        if not t or str(t).strip() == "":
            texts[i] = preprocess_indonesia(df_top.iloc[i]['isi']) if bahasa=='id' else preprocess_english(df_top.iloc[i]['isi'])

    vec = TfidfVectorizer().fit_transform(texts)
    sim_matrix = cosine_similarity(vec)

    # -----------------------
    # BUILD GRAPH
    # -----------------------
    G = nx.Graph()

    for i in range(len(df_top)):
        label = str(df_top.iloc[i]['judul'])[:60]
        G.add_node(i, label=label)

    for i in range(len(df_top)):
        for j in range(i+1, len(df_top)):
            if sim_matrix[i, j] >= threshold_cld:
                G.add_edge(i, j, weight=float(sim_matrix[i, j]))

    st.write("Nodes:", G.number_of_nodes(), "Edges:", G.number_of_edges())

    # -----------------------
    # DRAW GRAPH (ANTI ERROR LABEL)
    # -----------------------
    pos = nx.spring_layout(G, k=0.5, seed=42)
    fig, ax = plt.subplots(figsize=(12, 8))

    nx.draw_networkx_nodes(G, pos, node_size=240, ax=ax)
    labels = {n: G.nodes[n].get('label', str(n)) for n in G.nodes}
    nx.draw_networkx_labels(G, pos, labels, font_size=7, ax=ax)
    nx.draw_networkx_edges(G, pos, alpha=0.6, ax=ax)

    ax.axis('off')
    st.pyplot(fig)

    # -----------------------
    # DOWNLOAD CLD
    # -----------------------
    buf = BytesIO()
    fig.savefig(buf, format="png", bbox_inches='tight')
    buf.seek(0)
    st.download_button(
        "Download CLD (PNG)",
        buf,
        file_name=f"cld_user_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png",
        mime="image/png"
    )

    # -----------------------
    # GRAPH STATISTICS
    # -----------------------
    degrees = dict(G.degree())
    if degrees:
        st.write("Max degree:", max(degrees.values()))
        st.write("Avg degree:", round(sum(degrees.values()) / len(degrees), 2))

# -----------------------
# PAGE: About
# -----------------------
elif menu == "About":
    st.title("About dan Petunjuk")
    st.markdown("""
    **Aplikasi Deteksi Kemiripan Berita**
    
    Sistem Deteksi Kemiripan Berita adalah aplikasi berbasis web untuk mengidentifikasi berita yang mirip atau terduplikasi.
    Aplikasi ini memanfaatkan teknik pemrosesan bahasa alami dan perhitungan kemiripan dokumen untuk menganalisis isi berita.

    **Catatan Penggunaan**
    - Pengguna melakukan login ke aplikasi.
    - Pengguna memilih atau mengunggah berita yang akan dianalisis.
    - Pengguna mengatur parameter analisis, seperti pilihan bahasa dan ambang batas kemiripan.
    - Pengguna menjalankan proses deteksi untuk memperoleh daftar berita yang paling mirip beserta nilai kemiripannya.
    - Pengguna dapat melihat visualisasi hasil analisis dan mengunduh data bila diperlukan.
    """)

