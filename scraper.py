import requests
from bs4 import BeautifulSoup
from newspaper import Article
from urllib.parse import urljoin, urlparse
import time

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
}
DEFAULT_DELAY = 1.0

def safe_get(url, timeout=10):
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        r.raise_for_status()
        time.sleep(DEFAULT_DELAY)
        return r.text
    except Exception as e:
        print("GET error:", url, e)
        return None


# ================================
# UNIVERSAL SCRAPER (NEWSPAPER)
# ================================
def scrape_universal(url):
    try:
        art = Article(url)
        art.download()
        art.parse()
        return {
            "url": url,
            "judul": art.title,
            "isi": art.text,
            "tanggal": art.publish_date,
            "sumber": urlparse(url).netloc
        }
    except Exception as e:
        print("newspaper failed:", url, e)
        html = safe_get(url)
        if not html:
            return None

        soup = BeautifulSoup(html, "lxml")
        title_tag = soup.find("title")
        title = title_tag.text.strip() if title_tag else ""
        paras = [p.get_text(strip=True) for p in soup.find_all("p")]
        text = "\n\n".join(paras)[:100000]

        return {
            "url": url,
            "judul": title,
            "isi": text,
            "tanggal": None,
            "sumber": urlparse(url).netloc
        }


# ================================
# HOMEPAGE CRAWLER
# ================================
def collect_links_from_homepage(home_url, limit=30):
    html = safe_get(home_url)
    if not html:
        return []

    soup = BeautifulSoup(html, "lxml")
    links = set()

    domain = home_url.split("//")[-1].split("/")[0]

    for a in soup.find_all("a", href=True):
        href = a["href"]

        if href.startswith("/"):
            href = urljoin(home_url, href)

        if domain in href and href.startswith("http"):
            links.add(href.split("#")[0])

        if len(links) >= limit:
            break

    return list(links)


# ================================
# SITE-SPECIFIC SCRAPER (DETIK)
# ================================
def scrape_detik(url):
    html = safe_get(url)
    if not html:
        return None

    soup = BeautifulSoup(html, "lxml")

    try:
        title = soup.select_one('h1[itemprop="headline"]').get_text(strip=True)
    except:
        title = soup.title.string if soup.title else ""

    paras = [p.get_text(strip=True) for p in soup.select('div.detail__body-text > p')]
    text = "\n\n".join(paras)

    return {
        "url": url,
        "judul": title,
        "isi": text,
        "tanggal": None,
        "sumber": "detik.com"
    }
