# semantic_update.py
import pandas as pd
from sqlalchemy import create_engine
import re
import nltk
from Sastrawi.Stemmer.StemmerFactory import StemmerFactory
from nltk.stem import WordNetLemmatizer
from nltk.corpus import stopwords
from nltk.tokenize import RegexpTokenizer

engine = create_engine("mysql+pymysql://root:@localhost/berita_similarity")
df = pd.read_sql("SELECT id, bahasa, isi FROM berita", engine)

factory = StemmerFactory()
stemmer = factory.create_stemmer()
tokenizer = RegexpTokenizer(r'\w+')
lemmatizer = WordNetLemmatizer()
stop_id = set(stopwords.words('indonesian'))
stop_en = set(stopwords.words('english'))

def preprocess_id(text):
    if not isinstance(text, str): return ""
    text = text.lower()
    text = re.sub(r'[^\w\s]', '', text)
    tokens = tokenizer.tokenize(text)
    return ' '.join([stemmer.stem(w) for w in tokens if w not in stop_id])

def preprocess_en(text):
    if not isinstance(text, str): return ""
    tokens = tokenizer.tokenize(text.lower())
    return ' '.join([lemmatizer.lemmatize(w) for w in tokens if w not in stop_en])

updates = []
for idx, row in df.iterrows():
    s = preprocess_id(row['isi']) if row['bahasa']=='id' else preprocess_en(row['isi'])
    updates.append((s, row['id']))

conn = engine.raw_connection()
cur = conn.cursor()
for s, idv in updates:
    cur.execute("UPDATE berita SET semantic_isi=%s WHERE id=%s", (s, idv))
conn.commit()
cur.close()
conn.close()
print("semantic update done")
