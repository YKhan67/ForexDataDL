import os
import time
import requests
from bs4 import BeautifulSoup
import logging
import config

# Histdata constants
BASE_URL = "https://www.histdata.com/download-free-forex-historical-data/"
POST_URL = "https://www.histdata.com/get.php"

def get_session():
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Referer": BASE_URL
    })
    return session

def download_file(pair, year, month=None, session=None):
    if session is None:
        session = get_session()
    
    # Target path
    save_dir = os.path.join(config.DOWNLOAD_DIR, pair, str(year))
    os.makedirs(save_dir, exist_ok=True)

    # PRE-CHECK: See if a file for this year/month already exists locally
    # HistData files follow a predictable pattern
    suffix = str(month).zfill(2) if month else ""
    pattern = f"M1{year}{suffix}.zip"
    if os.path.exists(save_dir):
        for existing_file in os.listdir(save_dir):
            if pattern in existing_file and existing_file.endswith('.zip'):
                logging.info(f"Skipping download: {existing_file} already exists locally.")
                return os.path.join(save_dir, existing_file)
    
    # Histdata URL format
    # Yearly: ?/ascii/1-minute-bar-quotes/EURUSD/2023
    # Monthly: ?/ascii/1-minute-bar-quotes/EURUSD/2024/1
    pair_url = pair.upper()
    if month:
        url = f"{BASE_URL}?/ascii/1-minute-bar-quotes/{pair_url}/{year}/{month}"
        datemonth = f"{year}{str(month).zfill(2)}"
    else:
        url = f"{BASE_URL}?/ascii/1-minute-bar-quotes/{pair_url}/{year}"
        datemonth = str(year)
    
    retries = config.RETRY_COUNT
    for attempt in range(retries):
        try:
            # 1. Get the page to find the 'tk' token
            response = session.get(url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Check if there's a specific message saying no data
            if "No data available" in response.text or "Not Found" in response.text:
                logging.info(f"Data not yet available for {pair} {year}" + (f"/{month}" if month else ""))
                return None

            # Find the form that has the 'tk' input
            tk_input = soup.find('input', {'id': 'tk'}) or soup.find('input', {'name': 'tk'})
            if not tk_input:
                # Sometimes the form is hidden or has a different ID
                logging.debug(f"Page content snippet: {response.text[:500]}")
                logging.info(f"Token (tk) input not found for {pair} {year}" + (f"/{month}" if month else ""))
                return None
            
            tk = tk_input['value']
            
            # 2. POST to get the file
            data = {
                "tk": tk,
                "date": str(year),
                "datemonth": datemonth,
                "platform": "ASCII",
                "timeframe": "M1",
                "fxpair": pair.upper()
            }
            
            # Update referer to the current page
            session.headers.update({"Referer": url})
            
            # Histdata requires a small delay to be "polite"
            time.sleep(1)
            
            post_response = session.post(POST_URL, data=data, stream=True, timeout=60)
            post_response.raise_for_status()
            
            # Get filename from content-disposition if possible
            cd = post_response.headers.get('content-disposition')
            if cd and 'filename=' in cd:
                filename = cd.split('filename=')[1].strip('"')
            else:
                # Fallback filename
                suffix = str(month).zfill(2) if month else ""
                filename = f"HISTDATA_COM_ASCII_{pair.upper()}_M1{year}{suffix}.zip"
            
            file_path = os.path.join(save_dir, filename)
            
            if os.path.exists(file_path):
                logging.info(f"File already exists: {file_path}")
                return file_path

            with open(file_path, 'wb') as f:
                for chunk in post_response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            logging.info(f"Downloaded: {file_path}")
            return file_path

        except Exception as e:
            wait = 2 ** attempt
            logging.warning(f"Attempt {attempt+1} failed for {pair} {year}" + (f"/{month}" if month else "") + f": {e}. Retrying in {wait}s...")
            time.sleep(wait)
            
            if "429" in str(e):
                time.sleep(10) # Longer wait for rate limiting
                
    logging.error(f"Failed to download {pair} {year}" + (f"/{month}" if month else "") + f" after {retries} attempts.")
    return None
