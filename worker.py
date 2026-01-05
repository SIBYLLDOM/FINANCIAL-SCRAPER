import os
import redis
import json
import sys
import time
from playwright.sync_api import sync_playwright

# Add current dir to path to import run_keyword
sys.path.append(os.getcwd())
import run_keyword
from browser import get_browser

# Override redis host for docker
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))

r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

JOBS_QUEUE = "jobs_queue"
RESULTS_QUEUE = "results_queue"

def on_basic_data(data):
    """Callback to push basic info to Redis."""
    payload = {
        "type": "basic",
        "content": data
    }
    r.lpush(RESULTS_QUEUE, json.dumps(payload))
    # print(f"   📤 Sent Basic Info: {data.get('bid_no')}")

def on_tech_data(headers, rows):
    """Callback to push tech data to Redis."""
    payload = {
        "type": "tech",
        "content": {"headers": headers, "rows": rows}
    }
    r.lpush(RESULTS_QUEUE, json.dumps(payload))
    # print(f"   📤 Sent Technical Data")

def on_fin_data(headers, rows):
    """Callback to push financial data to Redis."""
    payload = {
        "type": "fin",
        "content": {"headers": headers, "rows": rows}
    }
    r.lpush(RESULTS_QUEUE, json.dumps(payload))
    # print(f"   📤 Sent Financial Data")

def run_worker():
    print(f"👷 Worker started. Connecting to Redis at {REDIS_HOST}...")

    # Initialize Browser ONCE per worker to save startup time
    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
    # We create a new context for each keyword to ensure clean state, or reuse?
    # Reusing context is faster but risky for detection. Let's reuse context but clear cookies if needed.
    # For now, simplistic approach: one context per keyword to be safe.
    
    while True:
        # Blocking pop - wait for work
        print(f"⏳ Waiting for job...")
        _, keyword = r.brpop(JOBS_QUEUE)
        
        print(f"🚀 Received keyword: {keyword}")
        
        context = browser.new_context()
        page = context.new_page()
        
        try:
            # We assume current_serial doesn't matter much per worker batch, 
            # OR we need to coordinate it. 
            # In distributed scraping, 'serial_no' across global CSV is hard to sync perfectly.
            # Manager writes rows one by one. Manager could maintain serial number? 
            # Actually, `run_keyword` generates serials based on page application.
            # Only `extractor.py` generates serials? 
            
            # CRITICAL: `extract_current_page` in `run_keyword.py` reads local CSV to determine serial.
            # In Docker, local CSV is empty.
            # So `start_serial` will always start at 1 for every keyword batch.
            # This is a limitation. If user needs globally unique serials, Manager should assign them.
            # For now, let's just run it. The `serial_no` in the output will be per-keyword-batch (1..N).
            
            # Setup callbacks
            cbs = {
                "on_basic": on_basic_data,
                "on_tech": on_tech_data,
                "on_fin": on_fin_data
            }
            
            # Prepare Page (Go to site, apply filters stuff is inside process_single_keyword?) 
            # run_keyword.run_keyword() does setup. process_single_keyword assumes valid page.
            # We need to do the setup here.
            
            page.goto(run_keyword.SITE_URL, timeout=60000)
            page.wait_for_load_state("networkidle")
            run_keyword.apply_filters(page)
            page.wait_for_load_state("networkidle")
            
            # Execute
            
            # Clean up local ROW_CSV to ensure headers are correct and logic is isolated
            if os.path.exists(run_keyword.ROW_CSV):
                os.remove(run_keyword.ROW_CSV)
            run_keyword.init_row_csv(run_keyword.ROW_CSV)
            
            run_keyword.process_single_keyword(page, keyword, context, current_serial=1, callbacks=cbs)
            
            print(f"✅ Finished keyword: {keyword}")
        
        except Exception as e:
            print(f"❌ Error processing {keyword}: {e}")
        finally:
            context.close()

if __name__ == "__main__":
    run_worker()
