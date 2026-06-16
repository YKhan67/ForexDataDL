import pandas as pd
from sqlalchemy.dialects.postgresql import insert
from tqdm import tqdm
from .models import OHLCVBar, CurrencyPair
from .db_connector import engine, SessionLocal
import logging
from datetime import timedelta, timezone

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_pair_id(symbol):
    session = SessionLocal()
    try:
        pair = session.query(CurrencyPair).filter(CurrencyPair.symbol == symbol.upper()).first()
        if not pair:
            pair = CurrencyPair(symbol=symbol.upper())
            session.add(pair)
            session.commit()
            session.refresh(pair)
        return pair.id
    finally:
        session.close()

def process_csv(file_path, symbol, timeframe, chunk_size=50000):
    """
    High-performance migration for large CSV files.
    Assumes HistData format: timestamp, open, high, low, close, volume
    Converts EST (UTC-5) to UTC.
    """
    pair_id = get_pair_id(symbol)
    EST = timezone(timedelta(hours=-5))
    
    # Peek at delimiter
    with open(file_path, 'r') as f:
        head = f.read(1024)
        delimiter = ';' if ';' in head else ','

    # Get total lines for progress bar
    try:
        with open(file_path, 'r') as f:
            total_lines = sum(1 for _ in f)
    except Exception:
        total_lines = None

    # HistData files often don't have headers
    col_names = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
    reader = pd.read_csv(file_path, delimiter=delimiter, names=col_names, chunksize=chunk_size)
    
    with tqdm(total=total_lines, desc=f"Migrating {symbol}") as pbar:
        for chunk in reader:
            # 1. Validation & Transformation
            chunk['timestamp'] = pd.to_datetime(chunk['timestamp'], format='mixed')
            
            # Localize to EST and convert to UTC
            chunk['timestamp'] = chunk['timestamp'].dt.tz_localize(EST).dt.tz_convert(timezone.utc)
            
            # Validation: prices > 0
            mask = (chunk['open'] > 0) & (chunk['high'] > 0) & (chunk['low'] > 0) & (chunk['close'] > 0)
            valid_chunk = chunk[mask].copy()
            
            if len(valid_chunk) < len(chunk):
                logger.warning(f"Skipped {len(chunk) - len(valid_chunk)} rows with invalid prices.")

            # 2. Add required columns for ohlcv_bars table
            valid_chunk['pair_id'] = pair_id
            valid_chunk['timeframe'] = timeframe
            if 'spread_pips' not in valid_chunk.columns:
                valid_chunk['spread_pips'] = 0

            # 3. Batch Insert with ON CONFLICT DO NOTHING
            records = valid_chunk.to_dict(orient='records')
            if records:
                insert_with_on_conflict(records)
            
            pbar.update(len(chunk))

def insert_with_on_conflict(records):
    session = SessionLocal()
    try:
        stmt = insert(OHLCVBar).values(records)
        stmt = stmt.on_conflict_do_nothing(constraint='_pair_tf_ts_uc')
        session.execute(stmt)
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error(f"Error during batch insert: {e}")
    finally:
        session.close()
