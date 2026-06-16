import argparse
import sys
import os

# Add src to path if needed, but relative imports should work if run as module
# However, for a simple CLI, we can just import from src
from src.processor import process_csv

def main():
    parser = argparse.ArgumentParser(description="Forex Data Porter - High Performance CSV Migration")
    parser.add_argument("--file", required=True, help="Path to the CSV file")
    parser.add_argument("--symbol", help="Currency pair symbol (e.g., EURUSD). Inferred from filename if not provided.")
    parser.add_argument("--timeframe", default="M1", help="Data timeframe (default: M1)")
    parser.add_argument("--chunk-size", type=int, default=50000, help="Batch size for ingestion (default: 50000)")

    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"Error: File not found at {args.file}")
        sys.exit(1)

    symbol = args.symbol
    if not symbol:
        # Infer symbol from filename (e.g., EURUSD_2023.csv -> EURUSD)
        filename = os.path.basename(args.file)
        symbol = filename.split('_')[0].split('.')[0].upper()
        print(f"Inferred symbol: {symbol}")

    print(f"Starting migration for {symbol} from {args.file}...")
    try:
        process_csv(args.file, symbol, args.timeframe, args.chunk_size)
        print("Migration completed successfully.")
    except Exception as e:
        print(f"Migration failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
