# GeM Financial Scraper (Multi-Worker Edition)

This system scrapes tender data from GeM (Government e-Marketplace) using distributed Docker workers for high speed.

## 🚀 Quick Start

### 1. Prerequisites
- **Docker Desktop** (Must be running)
- **Python ** (Installed locally)

### 2. First Time Setup
Open your terminal in this folder and start the worker infrastructure:

```bash
docker-compose up -d
```
*(This starts Redis and your 10 Worker containers in the background)*

---

## 🏃 Daily Usage
To run a new batch of keywords, follow these 3 steps:

### Step 1: Clear Previous Jobs (Optional but Recommended)
Prevents mixing old/stale jobs with new ones.
```bash
python reset_queue.py
```

### Step 2: Load Your Keywords
Make sure your keywords are in `keywords/keywords.csv`. Then run:
```bash
python manager.py load
```
*You should see a message confirming how many keywords were pushed to the queue.*

### Step 3: Start the Scraper Manager
This script listens to the workers and saves the data to your hard drive.
```bash
python manager.py
```
*Keep this window open. You will see "💾 Saved Table Data" logs as data flows in.*

---

## 📂 Output
Results are saved locally in the `output/` folder:
- `scraper_single_bid_results_basic.csv`
- `scraper_single_bid_results_technical.csv`
- `scraper_single_bid_results_financial.csv`

## ⚙️ How to Scale
Want more speed? You can increase the number of workers.
1. Open `docker-compose.yml`.
2. Find `replicas: 10`.
3. Change it to `20` (or any number).
4. Run `docker-compose up -d` to apply changes.

## 🛠️ Troubleshooting
- **Workers stopped?** Check logs: `docker-compose logs -f worker`
- **Output empty?** Ensure you ran `python manager.py` locally.
- **Python error?** Make sure you activated your venv: `venv\Scripts\activate`
