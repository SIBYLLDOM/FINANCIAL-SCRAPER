
import os
import time
import sys
import csv
import re
from bs4 import BeautifulSoup

import concurrent.futures
import threading

# Add api folder to path to import api logic
sys.path.append(os.path.join(os.getcwd(), 'api'))
from api import fetch_html, extract_basic_info, extract_tables

from browser import get_browser
from filters import apply_filters
from extractor import init_csv as init_row_csv, extract_current_page

# ---------------- CONFIG ----------------
SITE_URL = "https://bidplus.gem.gov.in/all-bids"
OUTPUT_DIR = "output"

# Output Files
ROW_CSV = os.path.join(OUTPUT_DIR, "scraper_rowdata.csv")
BASIC_CSV = os.path.join(OUTPUT_DIR, "scraper_single_bid_results_basic.csv")
TECH_CSV = os.path.join(OUTPUT_DIR, "scraper_single_bid_results_technical.csv")
FIN_CSV = os.path.join(OUTPUT_DIR, "scraper_single_bid_results_financial.csv")

# Global Lock for CSV writing
CSV_LOCK = threading.Lock()

def init_detailed_csvs():
    """Initializes the detailed CSVs with headers if they don't exist."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    pass

def save_dict_to_csv_append(data_dict, path):
    """Appends a dictionary as a single row CSV (keys as headers)."""
    with CSV_LOCK:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        file_exists = os.path.exists(path)
        
        # Check if effectively empty (whitespace only or 0 bytes)
        is_effectively_empty = not file_exists
        if file_exists:
            if os.path.getsize(path) == 0:
                is_effectively_empty = True
            else:
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read()
                    if not content.strip():
                        is_effectively_empty = True
        
        # If empty/whitespace, open in 'w' to truncate. Else 'a' to append.
        mode = "w" if is_effectively_empty else "a"
        
        with open(path, mode, newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=data_dict.keys())
            if is_effectively_empty:
                writer.writeheader()
            writer.writerow(data_dict)
    print(f"   ↳ Appended to {path}")

def save_table_to_csv_append(headers, rows, path):
    """Appends table data (list of lists) to CSV."""
    with CSV_LOCK:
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
        
        # If empty/whitespace, open in 'w' to truncate. Else 'a' to append.
        mode = "w" if is_effectively_empty else "a"
        
        with open(path, mode, newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if is_effectively_empty:
                writer.writerow(headers)
            writer.writerows(rows)
    print(f"   ↳ Appended to {path}")

def process_bid_result(url, bid_no, serial_no):
    """
    Fetches the bid result page and extracts details using api.py logic.
    Appends to 3 separate CSVs.
    """
    print(f"   ⏳ Fetching details from: {url}")
    try:
        html = fetch_html(url)
        soup = BeautifulSoup(html, "html.parser")
        
        # 1. Basic Info
        basic_data = extract_basic_info(soup)
        if basic_data and "bid_info" in basic_data:
            flat_data = {**basic_data.get("bid_info", {}), **basic_data.get("buyer_details", {})}
            if flat_data:
                # Insert serial_no and bid_no at the beginning
                flat_data = {"serial_no": serial_no, "bid_no": bid_no, **flat_data}
                save_dict_to_csv_append(flat_data, BASIC_CSV)
        
        # 2. Tables (Technical / Financial)
        tech, fin = extract_tables(soup)
        
        if tech:
            if "headers" in tech and "rows" in tech:
                tech["headers"].insert(0, "bid_no")
                tech["headers"].insert(0, "serial_no")
                for r in tech["rows"]:
                    r.insert(0, bid_no)
                    r.insert(0, serial_no)
                save_table_to_csv_append(tech["headers"], tech["rows"], TECH_CSV)
        
        if fin:
            if "headers" in fin and "rows" in fin:
                fin["headers"].insert(0, "bid_no")
                fin["headers"].insert(0, "serial_no")
                for r in fin["rows"]:
                    r.insert(0, bid_no)
                    r.insert(0, serial_no)
                save_table_to_csv_append(fin["headers"], fin["rows"], FIN_CSV)
            
    except Exception as e:
        print(f"   ❌ Error processing detail page: {e}")

# ... (Search and extract_total_counts remain the same) ...

# In run_keyword, update the loop:

    # ... (Setup code same as before) ...
        
        # Initialize ThreadPool
        # We start it outside the loop or inside? Inside is fine if we wait for results.
        # Actually better to keep executor open.
        
        while True:
            # ... (Keyword input and Search logic same as before) ...

            # ... (Pagination logic) ...
            
            while page_no <= total_pages:
                # ... (Page checks same as before) ...
                
                # C. EXTRACT ROWS
                # ... 

                # D. PROCESS DETAILED ROWS (NEW ONES ONLY)
                new_rows = []
                # ... (Read new rows logic same as before) ...
                
                print(f"   ✅ Extracted {len(new_rows)} new rows from Page {page_no}. Starting detailed extraction (Parallel)...")

                tasks = []
                with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
                    for row in new_rows:
                        bid_res_url = row.get("bid_result_url")
                        if bid_res_url:
                            # Submit task
                            tasks.append(
                                executor.submit(process_bid_result, bid_res_url, row.get('bid_no'), row.get('serial_no'))
                            )
                        else:
                            print(f"      ⏩ Skipping detailed extraction for {row.get('bid_no')} (No result URL)")
                    
                    # Wait for all tasks to complete before moving to next page
                    # This prevents overwhelming the system if many pages are scraped fast
                    concurrent.futures.wait(tasks)

                # E. NEXT PAGE NAVIGATION
                # ...

def search_keyword(page, keyword):
    """
    Inputs the keyword into the search bar and triggers the search.
    """
    print(f"\n🔍 Searching for Keyword: {keyword}")
    
    # Wait for the search bar to be visible
    search_input = page.locator("#searchBid")
    search_input.wait_for(state="visible", timeout=10000)
    
    # Clear and fill the search bar
    search_input.fill("")
    search_input.fill(keyword)
    
    # Try clicking the search button for better reliability
    search_btn = page.locator("#searchBidRA")
    if search_btn.count() > 0:
        search_btn.click()
    else:
        # Fallback to Enter if button not found (though it should be there)
        search_input.press("Enter")
    
    # Wait for the table/results to refresh.
    # Sometimes networkidle is too fast if the search is AJAX
    page.wait_for_load_state("networkidle")
    time.sleep(4)  # Increased wait slightly to ensure results render 

def extract_total_counts(page):
    """
    Extracts total records and total pages from the customized pagination bar.
    """
    page.goto(f"{SITE_URL}", timeout=0, wait_until="networkidle")
    time.sleep(1.5)
    
    # Apply sorting if needed (optional based on user preference, but good for consistency)
    # apply_sorting(page) # Taking from pagination.py if needed, but keeping simple for now

    total_records = 0
    total_pages = 1

    records_el = page.query_selector("span.pos-bottom")
    if records_el:
        txt = records_el.inner_text()
        m = re.search(r"of\s+(\d+)\s+records", txt)
        if m:
            total_records = int(m.group(1))

    last_page_el = page.query_selector(
        "#light-pagination a.page-link:nth-last-child(2)"
    )
    if last_page_el:
        t = (last_page_el.inner_text()).strip()
        if t.isdigit():
            total_pages = int(t)

    return total_records, total_pages

def run_keyword():
    print("\n🟡 PHASE-1: Keyword Scraper Started")

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    playwright, browser, page = get_browser()
    context = page.context

    # Keep track of serial number across multiple searches if desired, 
    # but extractor logic usually takes a start_serial.
    # We can read the existing file to find the next serial.
    # Keep track of serial number across multiple searches.
    # We read the existing file to find the next serial.
    current_serial = 1
    if os.path.exists(ROW_CSV) and os.path.getsize(ROW_CSV) > 0:
        try:
            with open(ROW_CSV, "r", encoding="utf-8") as f:
                reader = csv.reader(f)
                rows = [r for r in reader if any(field.strip() for field in r)] # Filter empty rows
                
                if len(rows) > 1: # Header + at least one data row
                    last_serial = rows[-1][0].strip()
                    if last_serial.isdigit():
                        current_serial = int(last_serial) + 1
        except Exception as e:
            print(f"⚠️ Warning reading existing serial: {e}")
            pass

    try:
        page.goto(SITE_URL, timeout=60000)
        page.wait_for_load_state("networkidle")

        # Apply filters
        apply_filters(page)
        page.wait_for_load_state("networkidle")

        # Initialize main row CSV (creates header if file missing or empty)
        init_row_csv(ROW_CSV)

        while True:
            keyword = input("\n⌨️ Enter Keyword to search (or 'q' to quit): ").strip()
            
            if keyword.lower() == 'q':
                break
                
            if not keyword:
                print("⚠️ Please enter a valid Keyword.")
                continue

            # Search
            search_keyword(page, keyword)

            # Check for results
            if page.locator("div.card").count() == 0:
                print("❌ No results found for this Keyword.")
                continue

            # --- PAGINATION LOGIC (CUSTOM GEM) ---
            
            # 1. Get total pages first
            total_records = 0
            total_pages = 1
            
            try:
                # Get record count
                records_el = page.query_selector("span.pos-bottom")
                if records_el:
                    txt = records_el.inner_text()
                    m = re.search(r"of\s+(\d+)\s+records", txt)
                    if m:
                        total_records = int(m.group(1))
                
                # Robust Page Count Extraction
                # Get all elements in pagination (spans and anchors)
                paging_items = page.query_selector_all("#light-pagination > *")
                page_nums = []
                for item in paging_items:
                    t = item.inner_text().strip()
                    if t.isdigit():
                        page_nums.append(int(t))
                
                if page_nums:
                    total_pages = max(page_nums)
                    
            except Exception as e:
                print(f"⚠️ Error reading pagination counts: {e}")

            print(f"📊 Found {total_records} records across {total_pages} pages.")

            page_no = 1
            
            while page_no <= total_pages:
                print(f"\n📄 Processing Page {page_no}/{total_pages}...")

                # A. SCROLL TO TOP
                page.evaluate("window.scrollTo(0, 0)")
                time.sleep(0.5)

                # B. SOFT WAIT FOR CARDS
                # Poll until cards exist, but don't crash
                max_retries = 30 # 30 * 0.5s = 15s max
                cards_found = False
                for _ in range(max_retries):
                    if page.locator("div.card").count() > 0:
                        cards_found = True
                        break
                    time.sleep(0.5)
                
                if not cards_found:
                    print("⚠️ No cards found after wait. Moving to next check...")

                # Capture how many rows currently exist in CSV to identify new ones
                existing_row_count = 0
                if os.path.exists(ROW_CSV):
                    with open(ROW_CSV, "r", encoding="utf-8") as f:
                        existing_row_count = sum(1 for row in f)

                # C. EXTRACT ROWS
                print("   ↳ Extracting rows...")
                next_serial = extract_current_page(
                    page=page,
                    csv_path=ROW_CSV,
                    start_serial=current_serial,
                    browser_context=context,
                    result_csv_path=None
                )
                
                # Update serial for next time
                current_serial = next_serial

                # D. PROCESS DETAILED ROWS (NEW ONES ONLY)
                new_rows = []
                if os.path.exists(ROW_CSV):
                    with open(ROW_CSV, "r", encoding="utf-8") as f:
                        reader = csv.DictReader(f)
                        all_rows = list(reader)
                        start_index = existing_row_count - 1
                        if start_index < 0: start_index = 0
                        new_rows = all_rows[start_index:]
                
                print(f"   ✅ Extracted {len(new_rows)} new rows from Page {page_no}. Starting detailed extraction (Parallel)...")

                tasks = []
                with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
                    for row in new_rows:
                        bid_res_url = row.get("bid_result_url")
                        if bid_res_url:
                            # Submit task
                            tasks.append(
                                executor.submit(process_bid_result, bid_res_url, row.get('bid_no'), row.get('serial_no'))
                            )
                        else:
                            print(f"      ⏩ Skipping detailed extraction for {row.get('bid_no')} (No result URL)")
                    
                    # Wait for all tasks to complete before moving to next page
                    # This prevents overwhelming the system if many pages are scraped fast
                    concurrent.futures.wait(tasks)

                # E. NEXT PAGE NAVIGATION
                if page_no < total_pages:
                    next_page_num = page_no + 1
                    selector = f'a.page-link[href="#page-{next_page_num}"]'
                    print(f"   ⏭️ Attempting to click Page {next_page_num} link: {selector}")
                    
                    try:
                        next_link = page.locator(selector).first
                        if next_link.count() > 0:
                            # Use force click or JS click as recommended
                            try:
                                next_link.click(force=True, timeout=3000)
                            except:
                                print("      ⚠️ Click failed, trying JS click...")
                                page.evaluate(f"document.querySelector('{selector}').click()")
                            
                            # F. WAIT FOR RE-RENDER
                            time.sleep(3) 
                        else:
                            print(f"   ⚠️ Link for Page {next_page_num} not found. Stopping pagination.")
                            break
                    except Exception as e:
                         print(f"   ⚠️ Navigation error: {e}")
                         break
                
                page_no += 1

            print(f"\n✅ Completed processing for keyword: '{keyword}'")

    except Exception as e:
        print(f"\n❌ An error occurred: {e}")
    finally:
        print("\n🛑 Closing browser...")
        browser.close()
        playwright.stop()

if __name__ == "__main__":
    run_keyword()
