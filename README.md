# Forex Data Downloader (HistData.com)

A Python CLI application to download historical forex data (M1 OHLCV) from histdata.com and load it into a PostgreSQL database.

## Features
- Downloads monthly ZIP files for specified pairs and years.
- Extracts and parses CSV data.
- Bulk upserts data into PostgreSQL using SQLAlchemy.
- Parallel processing with rate limiting consideration.
- Idempotent: skips already downloaded/processed files.

## Setup

1. **Clone the repository** (or copy the files).
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure Database**:
   - Install PostgreSQL.
   - Create a database (e.g., `forex_db`).
   - Copy `.env.example` to `.env` and update your credentials:
     ```bash
     cp .env.example .env
     ```
4. **Usage**:
   ```bash
   # Download EURUSD for the last 5 years
   python main.py --pairs EURUSD --years 5

   # Download multiple pairs
   python main.py --pairs EURUSD --pairs GBPUSD --years 2

   # Download all supported pairs for a specific range
   python main.py --pairs all --start-year 2020 --end-year 2022
   ```

## Supported Pairs
EURUSD, GBPUSD, USDJPY, USDCHF, AUDUSD, USDCAD, NZDUSD, EURGBP, EURJPY, GBPJPY.

## Notes
- **Rate Limiting**: The application includes a 1-second delay between requests and handles HTTP 429 status codes with an exponential backoff.
- **Database Schema**: The app automatically creates the `forex_ohlcv` table upon first run.
- **Data Source**: Data is sourced from [HistData.com](https://www.histdata.com/). Be mindful of their terms of service.
