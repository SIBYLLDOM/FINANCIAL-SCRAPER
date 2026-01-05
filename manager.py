import redis
import json
import time
import os
import csv
import sys
from concurrent.futures import ThreadPoolExecutor

# Reuse CSV writing logic from run_keyword (or duplicate it for simplicity since we want manager to be standalone)
# For robustness, we'll redefine the writing logic here to ensure it's self-contained.

OUTPUT_DIR = "output"
BASIC_CSV = os.path.join(OUTPUT_DIR, "scraper_single_bid_results_basic.csv")
TECH_CSV = os.path.join(OUTPUT_DIR, "scraper_single_bid_results_technical.csv")
FIN_CSV = os.path.join(OUTPUT_DIR, "scraper_single_bid_results_financial.csv")

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))

r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

JOBS_QUEUE = "jobs_queue"
RESULTS_QUEUE = "results_queue"

def save_dict_to_csv_append(data_dict, path):
    """Appends a dictionary as a single row CSV (keys as headers)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    file_exists = os.path.exists(path)
    
    is_effectively_empty = not file_exists
    if file_exists:
        if os.path.getsize(path) == 0:
            is_effectively_empty = True
        else:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
                if not content.strip():
                    is_effectively_empty = True
    
    mode = "w" if is_effectively_empty else "a"
    
    with open(path, mode, newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=data_dict.keys())
        if is_effectively_empty:
            writer.writeheader()
        writer.writerow(data_dict)
    print(f"   💾 Saved Basic Info: {data_dict.get('bid_no')}")

def save_table_to_csv_append(headers, rows, path, bid_no):
    """Appends table data (list of lists) to CSV."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    file_exists = os.path.exists(path)
    
    is_effectively_empty = not file_exists
    if file_exists:
        if os.path.getsize(path) == 0:
            is_effectively_empty = True
        else:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
                if not content.strip():
                    is_effectively_empty = True
    
    mode = "w" if is_effectively_empty else "a"
    
    with open(path, mode, newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_effectively_empty:
            writer.writerow(headers)
        writer.writerows(rows)
    print(f"   💾 Saved Table Data: {bid_no}")

def load_keywords():
    """Loads keywords from keywords.csv and pushes to Redis."""
    KEYWORDS_FILE = os.path.join("keywords", "keywords.csv")
    if not os.path.exists(KEYWORDS_FILE):
        print(f"❌ {KEYWORDS_FILE} not found!")
        return
    
    with open(KEYWORDS_FILE, "r") as f:
        reader = csv.reader(f)
        count = 0
        for row in reader:
            if row and row[0].strip():
                keyword = row[0].strip()
                r.lpush(JOBS_QUEUE, keyword)
                count += 1
    print(f"✅ Pushed {count} keywords to '{JOBS_QUEUE}'")

def process_results():
    """
    Infinite loop popping from results_queue and writing to CSV.
    This creates a single writer process, avoiding lock contention/corruption.
    """
    print(f"👀 Manager listening on '{RESULTS_QUEUE}'...")
    while True:
        # Blocking pop
        _, data_json = r.brpop(RESULTS_QUEUE)
        try:
            data = json.loads(data_json)
            dtype = data.get("type")
            content = data.get("content")
            
            if dtype == "basic":
                save_dict_to_csv_append(content, BASIC_CSV)
            
            elif dtype == "tech":
                headers = content.get("headers")
                rows = content.get("rows")
                # We extract bid_no from first row for logging (it's at index 1 now: serial, bid_no)
                bid_no = rows[0][1] if rows and len(rows[0]) > 1 else "?"
                save_table_to_csv_append(headers, rows, TECH_CSV, bid_no)

            elif dtype == "fin":
                headers = content.get("headers")
                rows = content.get("rows")
                bid_no = rows[0][1] if rows and len(rows[0]) > 1 else "?"
                save_table_to_csv_append(headers, rows, FIN_CSV, bid_no)

        except Exception as e:
            print(f"❌ Error processing result: {e}")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "load":
        load_keywords()
    else:
        # Default mode: Process Results (Writer)
        # You can run 'python manager.py load' to just load queue.
        # Running 'python manager.py' starts the writer.
        process_results()
