from scraper import collect_links_from_homepage, scrape_universal
from sqlalchemy import create_engine
from tqdm import tqdm
import pymysql

# ================================
# KONEKSI DATABASE
# ================================
engine = create_engine("mysql+pymysql://root:@localhost/berita_similarity")

# ================================
# TARGET SITUS (ID & EN)
# ================================
targets = [
    # Indonesia
    ("https://www.detik.com", "id"),
    ("https://www.kompas.com", "id"),
    ("https://www.republika.co.id", "id"),
    ("https://www.tempo.co", "id"),
    ("https://www.antaranews.com", "id"),
    ("https://www.liputan6.com", "id"),
    ("https://www.cnnindonesia.com", "id"),
    ("https://www.okezone.com", "id"),
    ("https://www.viva.co.id", "id"),
    ("https://www.suara.com", "id"),
    ("https://www.sindonews.com", "id"),
    ("https://kumparan.com", "id"),
    ("https://news.tvonenews.com", "id"),

    # English
    ("https://www.cnn.com", "en"),
    ("https://www.bbc.com/news", "en"),
    ("https://www.nytimes.com", "en"),
    ("https://www.theguardian.com", "en"),
    ("https://www.reuters.com", "en"),
    ("https://apnews.com", "en"),
    ("https://www.washingtonpost.com", "en"),
    ("https://www.aljazeera.com", "en"),
    ("https://www.nbcnews.com", "en"),
    ("https://abcnews.go.com", "en"),
]

# ================================
# INSERT KE DATABASE
# ================================
def insert_article(engine, item, bahasa):
    sql = """
    INSERT INTO berita 
    (bahasa, sumber, url, judul, isi, tanggal, semantic_isi)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE
        judul = VALUES(judul),
        isi = VALUES(isi),
        tanggal = VALUES(tanggal),
        semantic_isi = VALUES(semantic_isi)
    """

    conn = engine.raw_connection()
    cur = conn.cursor()

    cur.execute(sql, (
        bahasa,
        item.get("sumber"),
        item.get("url"),
        item.get("judul"),
        item.get("isi"),
        item.get("tanggal"),
        None   # semantic_isi akan diisi oleh proses NLP
    ))

    conn.commit()
    cur.close()
    conn.close()


# ================================
# MAIN PROCESS
# ================================
if __name__ == "__main__":

    for home, bahasa in targets:
        print(f"\nCollect links from: {home}")

        try:
            links = collect_links_from_homepage(home, limit=30)
        except Exception as e:
            print("Gagal ambil link:", e)
            continue

        for link in tqdm(links):
            try:
                art = scrape_universal(link)
            except Exception as e:
                print("Gagal scrape:", e)
                continue

            # validasi isi
            if art and art.get("isi") and len(art.get("isi")) > 400:
                insert_article(engine, art, bahasa)
