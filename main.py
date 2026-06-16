import os
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
import typer
from tqdm import tqdm
from datetime import datetime
import config
import downloader
import extractor
import db

app = typer.Typer()

# Setup logging
if not os.path.exists("logs"):
    os.makedirs("logs")

logger = logging.getLogger()
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

# File Handler
fh = logging.FileHandler("logs/app.log")
fh.setLevel(logging.DEBUG)
fh.setFormatter(formatter)
logger.addHandler(fh)

# Console Handler
ch = logging.StreamHandler()
ch.setLevel(logging.INFO)
ch.setFormatter(formatter)
logger.addHandler(ch)

def process_task(pair, year, month=None):
    try:
        # 0. DB Check: Skip if already in database
        if db.has_data(pair, year, month):
            return True, f"{pair} {year}" + (f"-{month}" if month else "") + ": Already in database (Skipped)"

        # 1. Download
        zip_path = downloader.download_file(pair, year, month)
        if not zip_path:
            return False, f"{pair} {year}" + (f"-{month}" if month else "") + ": Download failed"
        
        # 2. Extract
        extract_to = os.path.join(config.EXTRACT_DIR, pair, str(year))
        if month:
            extract_to = os.path.join(extract_to, str(month))
            
        csv_files = extractor.extract_zip(zip_path, extract_to)
        
        if not csv_files:
            return False, f"{pair} {year}" + (f"-{month}" if month else "") + ": No CSV files found in zip"
        
        # 3. Load to DB
        session = db.SessionLocal()
        total_rows = 0
        try:
            for csv_file in csv_files:
                data = extractor.parse_csv(csv_file, pair)
                if data:
                    logging.info(f"Uploading {len(data)} rows for {pair} {year}...")
                    # Batch processing
                    for i in range(0, len(data), config.BATCH_SIZE):
                        batch = data[i:i + config.BATCH_SIZE]
                        db.bulk_upsert(session, batch)
                        if i > 0 and i % (config.BATCH_SIZE * 5) == 0:
                             logging.info(f"Progress: {pair} {year} - {i} rows uploaded")
                    total_rows += len(data)
            return True, f"{pair} {year}" + (f"-{month}" if month else "") + f": Success ({total_rows} rows)"
        finally:
            session.close()

    except Exception as e:
        logging.exception(f"Error processing {pair} {year}" + (f"-{month}" if month else "") + f": {e}")
        return False, f"{pair} {year}" + (f"-{month}" if month else "") + f": Exception: {str(e)}"

@app.command()
def run(
    pairs: list[str] = typer.Option(None, help="Forex pairs to download (e.g. EURUSD GBPUSD). Defaults to config.SUPPORTED_PAIRS"),
    years: int = typer.Option(None, help="Number of years to go back from current year. Defaults to config.YEARS_DATA"),
    start_year: int = typer.Option(None, help="Start year (optional)"),
    end_year: int = typer.Option(None, help="End year (optional)")
):
    """
    Forex Data Downloader and Loader
    """
    db.init_db()

    # Determine pairs
    if not pairs or "all" in [p.lower() for p in pairs]:
        target_pairs = config.SUPPORTED_PAIRS
    else:
        target_pairs = pairs
    
    # Determine years
    years_to_back = years if years is not None else config.YEARS_DATA
    
    current_year = datetime.now().year
    if start_year and end_year:
        year_range = range(start_year, end_year + 1)
    else:
        year_range = range(current_year - years_to_back, current_year + 1)

    tasks = []
    for pair in target_pairs:
        for year in year_range:
            if year < current_year:
                # Completed year - download yearly ZIP
                tasks.append((pair, year, None))
            elif year == current_year:
                # Ongoing year - download monthly ZIPs up to previous month
                # Histdata usually doesn't have the current month until it's finished
                last_available_month = datetime.now().month - 1
                if last_available_month >= 1:
                    for month in range(1, last_available_month + 1):
                        tasks.append((pair, year, month))
                else:
                    logging.info(f"Skipping current year {year} for {pair} as no completed months are available yet.")

    results = []
    with ThreadPoolExecutor(max_workers=config.MAX_WORKERS) as executor:
        progress = tqdm(total=len(tasks), desc="Processing Pipeline")
        try:
            future_to_task = {executor.submit(process_task, p, y, m) for p, y, m in tasks}
            
            for future in as_completed(future_to_task):
                results.append(future.result())
                progress.update(1)
        except KeyboardInterrupt:
            logging.info("\nInterrupted by user. Shutting down...")
            executor.shutdown(wait=False, cancel_futures=True)
            progress.close()
            logging.info("Cleaned up pending tasks. Exiting.")
            return
        finally:
            progress.close()

    # Summary Report
    successes = [r for r in results if r[0]]
    failures = [r for r in results if not r[0]]

    logging.info("--- Summary Report ---")
    logging.info(f"Total tasks: {len(results)}")
    logging.info(f"Successful: {len(successes)}")
    logging.info(f"Failed: {len(failures)}")
    
    if failures:
        logging.info("--- Failures ---")
        for _, msg in failures:
            logging.info(msg)

if __name__ == "__main__":
    app()
