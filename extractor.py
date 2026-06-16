import os
import zipfile
import csv
from datetime import datetime, timedelta, timezone
import config

def extract_zip(zip_path, extract_to):
    if not os.path.exists(extract_to):
        os.makedirs(extract_to)
    
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(extract_to)
    return [os.path.join(extract_to, f) for f in os.listdir(extract_to) if f.endswith('.csv')]

def parse_csv(file_path, pair):
    """
    Parses HistData CSV files and maps them to the database schema.
    HistData Generic ASCII format: DateTime;Open;High;Low;Close;Volume
    Timezone: EST (UTC-5)
    """
    data = []
    # HistData default is EST (UTC-5) without DST.
    EST = timezone(timedelta(hours=-5))
    
    try:
        with open(file_path, mode='r', encoding='utf-8') as f:
            # Peek to detect delimiter
            head = f.read(1024)
            delimiter = ';' if ';' in head else ','
            f.seek(0)
            
            reader = csv.reader(f, delimiter=delimiter)
            for row in reader:
                if not row or len(row) < 6:
                    continue
                
                try:
                    ts_str = row[0].strip()
                    dt = None
                    # Supported formats: 20230101 000000 or 2023.01.01 00:00:00
                    for fmt in ("%Y%m%d %H%M%S", "%Y.%m.%d %H:%M:%S"):
                        try:
                            dt = datetime.strptime(ts_str, fmt)
                            # Assign EST and convert to UTC
                            dt = dt.replace(tzinfo=EST).astimezone(timezone.utc)
                            break
                        except ValueError:
                            continue
                    
                    if not dt:
                        continue

                    # Mapping to forex_ohlcv table
                    data.append({
                        'pair': pair.upper(),
                        'timestamp': dt,
                        'open': float(row[1]),
                        'high': float(row[2]),
                        'low': float(row[3]),
                        'close': float(row[4]),
                        'volume': int(float(row[5]))
                    })
                except (ValueError, IndexError):
                    continue
    except Exception as e:
        import logging
        logging.error(f"Error parsing {file_path}: {e}")

    return data
