import time
import subprocess
from datetime import datetime

while True:
    print("SCRAPING START:", datetime.now())
    subprocess.call(["python", "populate_db.py"])
    subprocess.call(["python", "semantic_update.py"])
    print("SCRAPING DONE")
    time.sleep(21600)  # 6 jam
