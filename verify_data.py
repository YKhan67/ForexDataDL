import os
import logging
import zipfile
import csv
from datetime import datetime, timedelta, timezone
import config
import db
from sqlalchemy import func

# Setup logging for verification
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

def count_csv_rows(zip_path):
    """Counts valid data rows in the ZIP's CSV without fully extracting to disk if possible, 
    but for simplicity, we'll extract to a temp location."""
    extract_to = "./temp_verify"
    if not os.path.exists(extract_to):
        os.makedirs(extract_to)
    
    row_count = 0
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            for file_info in zip_ref.infolist():
                if file_info.filename.endswith('.csv') or file_info.filename.endswith('.txt'):
                    with zip_ref.open(file_info) as f:
                        # Count lines
                        for line in f:
                            if line.strip():
                                row_count += 1
    except Exception as e:
        logging.error(f"Error reading ZIP {zip_path}: {e}")
    return row_count

def check_duplicates():
    """Checks the database for any duplicate pair/timestamp combinations."""
    session = db.SessionLocal()
    try:
        # Query for duplicates
        duplicates = session.query(
            db.ForexOHLCV.pair, 
            db.ForexOHLCV.timestamp, 
            func.count(db.ForexOHLCV.id)
        ).group_by(
            db.ForexOHLCV.pair, 
            db.ForexOHLCV.timestamp
        ).having(
            func.count(db.ForexOHLCV.id) > 1
        ).all()
        
        return duplicates
    finally:
        session.close()

def verify():
    logging.info("--- Starting Data Verification ---")
    
    # 1. Check for database-level duplicates
    logging.info("Checking for duplicates in database...")
    dupes = check_duplicates()
    if dupes:
        logging.error(f"FOUND {len(dupes)} DUPLICATE RECORDS!")
        for d in dupes[:10]: # Show first 10
            logging.error(f"Duplicate: {d}")
    else:
        logging.info("No duplicates found in database (Unique constraint is working).")

    # 2. Compare ZIP counts vs DB counts
    session = db.SessionLocal()
    try:
        total_csv_rows = 0
        total_db_rows = session.query(func.count(db.ForexOHLCV.id)).scalar()
        
        logging.info(f"Total rows in database: {total_db_rows}")
        logging.info("Verifying ZIP files...")

        for root, dirs, files in os.walk(config.DOWNLOAD_DIR):
            for file in files:
                if file.endswith('.zip'):
                    zip_path = os.path.join(root, file)
                    
                    # Infer pair and year from path
                    # downloads/{pair}/{year}/file.zip
                    parts = zip_path.replace("\\", "/").split('/')
                    pair = parts[-3].upper()
                    year = parts[-2]
                    
                    csv_count = count_csv_rows(zip_path)
                    total_csv_rows += csv_count
                    
                    # Check DB count for this specific pair and year
                    # Note: This is an approximation if multiple zips exist for one year
                    # For a more precise check, we'd need to parse the CSV timestamps
                    # but let's start with a pair-level check if it's a yearly zip.
                    
                    # We'll just print the per-file count for now
                    logging.info(f"File: {file} | CSV Rows: {csv_count}")

        logging.info("--- Verification Summary ---")
        logging.info(f"Aggregated CSV rows processed: {total_csv_rows}")
        logging.info(f"Total rows found in DB: {total_db_rows}")
        
        if total_csv_rows == total_db_rows:
            logging.info("SUCCESS: CSV and DB counts match exactly.")
        else:
            diff = total_csv_rows - total_db_rows
            if diff > 0:
                logging.warning(f"MISMATCH: {diff} rows are in CSVs but NOT in DB. (Likely skipped as duplicates or failed uploads)")
            else:
                logging.warning(f"MISMATCH: {abs(diff)} more rows in DB than in current local ZIPs.")

    finally:
        session.close()

if __name__ == "__main__":
    verify()
