#!/usr/bin/env python3
"""
Analyze BackMarket Price Data

Loads JSON files and creates pandas DataFrames for analysis.
"""

import json
import sys
from pathlib import Path
from typing import Optional
import pandas as pd


def load_json_file(filepath: Optional[str] = None, search_dir: Optional[str] = None) -> dict:
    """
    Load the most recent JSON file or a specified file.
    
    :param filepath: Optional path to specific JSON file
    :param search_dir: Optional directory to search for JSON files (default: current dir and backmarket dir)
    :return: Dictionary containing scraped data
    """
    if filepath:
        json_path = Path(filepath)
        if not json_path.exists():
            print(f"Error: File not found: {filepath}")
            sys.exit(1)
    else:
        # Try multiple locations to find JSON files
        search_dirs = []
        if search_dir:
            search_dirs.append(Path(search_dir))
        else:
            # Default: current directory and backmarket project directory
            search_dirs.append(Path('.'))
            # Try the backmarket project directory
            backmarket_dir = Path(__file__).parent if '__file__' in globals() else Path('.')
            search_dirs.append(backmarket_dir)
            # Also try parent/backmarket if running from different location
            if Path('../backmarket').exists():
                search_dirs.append(Path('../backmarket'))
        
        json_files = []
        for search_path in search_dirs:
            try:
                found = sorted(
                    search_path.glob('backmarket_prices_*.json'),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True
                )
                json_files.extend(found)
            except (OSError, PermissionError):
                continue
        
        if not json_files:
            print("Error: No JSON files found.")
            print(f"  Searched in: {[str(d) for d in search_dirs]}")
            print("  Use --file to specify a JSON file path")
            sys.exit(1)
        
        # Get the most recent file across all directories
        json_path = max(json_files, key=lambda p: p.stat().st_mtime)
        print(f"Loading most recent file: {json_path}")
    
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    return data


def create_dataframe(data: dict) -> pd.DataFrame:
    """
    Create a pandas DataFrame from scraped product data.
    
    :param data: Dictionary containing products list
    :return: pandas DataFrame
    """
    products = data.get('products', [])
    
    if not products:
        print("No products found in data")
        return pd.DataFrame()
    
    # Create DataFrame
    df = pd.DataFrame(products)
    
    # Convert price to numeric if it exists
    if 'price' in df.columns:
        df['price'] = pd.to_numeric(df['price'], errors='coerce')
    
    # Extract numeric values from storage and RAM for sorting/filtering
    if 'storage' in df.columns:
        # Extract number and unit from storage (e.g., "128 GB" -> 128, "GB")
        storage_parts = df['storage'].str.extract(r'(\d+)\s*(GB|TB)', expand=True)
        df['storage_gb'] = pd.to_numeric(storage_parts[0], errors='coerce')
        # Convert TB to GB
        df.loc[storage_parts[1] == 'TB', 'storage_gb'] *= 1000
        df['storage_unit'] = storage_parts[1]
    
    if 'ram' in df.columns:
        # Extract number from RAM (e.g., "8 GB RAM" -> 8)
        df['ram_gb'] = df['ram'].str.extract(r'(\d+)', expand=True)[0].astype(float)
    
    # Extract numeric year if it exists
    if 'year' in df.columns:
        df['year'] = pd.to_numeric(df['year'], errors='coerce')
    
    # Extract numeric screen size
    if 'screen_size' in df.columns:
        df['screen_inches'] = df['screen_size'].str.extract(r'(\d+(?:\.\d+)?)', expand=True)[0].astype(float)
    
    return df


def display_summary(df: pd.DataFrame):
    """Display summary statistics of the DataFrame."""
    print("\n" + "="*80)
    print("DATA SUMMARY")
    print("="*80)
    print(f"\nTotal products: {len(df)}")
    print(f"Columns: {', '.join(df.columns.tolist())}")
    
    if 'price' in df.columns:
        print(f"\nPrice Statistics:")
        print(f"  Min: ${df['price'].min():,.2f}")
        print(f"  Max: ${df['price'].max():,.2f}")
        print(f"  Mean: ${df['price'].mean():,.2f}")
        print(f"  Median: ${df['price'].median():,.2f}")
    
    if 'year' in df.columns:
        print(f"\nYear Range: {df['year'].min():.0f} - {df['year'].max():.0f}")
    
    if 'processor' in df.columns:
        print(f"\nProcessors:")
        processor_counts = df['processor'].value_counts()
        for proc, count in processor_counts.head(10).items():
            print(f"  {proc}: {count}")
    
    if 'screen_inches' in df.columns:
        print(f"\nScreen Sizes:")
        screen_counts = df['screen_inches'].value_counts().sort_index()
        for size, count in screen_counts.items():
            print(f"  {size}\": {count}")


def display_dataframe(df: pd.DataFrame, max_rows: int = 50):
    """Display the DataFrame in a readable format."""
    print("\n" + "="*80)
    print("PRODUCT DATA")
    print("="*80)
    
    # Select columns to display
    display_cols = ['title', 'price', 'condition', 'storage', 'ram', 
                    'processor', 'screen_size', 'year']
    
    # Only show columns that exist
    display_cols = [col for col in display_cols if col in df.columns]
    
    # Display DataFrame
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', None)
    pd.set_option('display.max_colwidth', 50)
    
    print(f"\n{df[display_cols].head(max_rows).to_string(index=True)}")
    
    if len(df) > max_rows:
        print(f"\n... and {len(df) - max_rows} more rows")


def filter_dataframe(df: pd.DataFrame, **kwargs) -> pd.DataFrame:
    """
    Filter DataFrame based on criteria.
    
    :param df: Input DataFrame
    :param kwargs: Filter criteria (e.g., min_price=500, max_price=1000, processor='M1')
    :return: Filtered DataFrame
    """
    filtered = df.copy()
    
    if 'min_price' in kwargs:
        filtered = filtered[filtered['price'] >= kwargs['min_price']]
    
    if 'max_price' in kwargs:
        filtered = filtered[filtered['price'] <= kwargs['max_price']]
    
    if 'processor' in kwargs:
        filtered = filtered[filtered['processor'].str.contains(kwargs['processor'], case=False, na=False)]
    
    if 'min_storage_gb' in kwargs:
        if 'storage_gb' in filtered.columns:
            filtered = filtered[filtered['storage_gb'] >= kwargs['min_storage_gb']]
    
    if 'min_ram_gb' in kwargs:
        if 'ram_gb' in filtered.columns:
            filtered = filtered[filtered['ram_gb'] >= kwargs['min_ram_gb']]
    
    if 'screen_size' in kwargs:
        if 'screen_inches' in filtered.columns:
            filtered = filtered[filtered['screen_inches'] == kwargs['screen_size']]
    
    if 'min_year' in kwargs:
        if 'year' in filtered.columns:
            filtered = filtered[filtered['year'] >= kwargs['min_year']]
    
    return filtered


def main():
    """Main function."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Analyze BackMarket price data')
    parser.add_argument('--file', '-f', help='Path to JSON file (default: most recent)')
    parser.add_argument('--dir', help='Directory to search for JSON files (default: current dir and script dir)')
    parser.add_argument('--summary', '-s', action='store_true', help='Show summary statistics')
    parser.add_argument('--display', '-d', type=int, default=50, help='Number of rows to display (default: 50)')
    parser.add_argument('--min-price', type=float, help='Filter by minimum price')
    parser.add_argument('--max-price', type=float, help='Filter by maximum price')
    parser.add_argument('--processor', help='Filter by processor (e.g., M1, M2, Core i5)')
    parser.add_argument('--min-storage', type=int, help='Filter by minimum storage (GB)')
    parser.add_argument('--min-ram', type=int, help='Filter by minimum RAM (GB)')
    parser.add_argument('--screen', type=float, help='Filter by screen size (inches)')
    parser.add_argument('--min-year', type=int, help='Filter by minimum year')
    parser.add_argument('--save-csv', help='Save filtered results to CSV file')
    
    args = parser.parse_args()
    
    # Load data
    print("="*80)
    print("BACKMARKET PRICE ANALYZER")
    print("="*80)
    
    data = load_json_file(args.file, search_dir=args.dir)
    print(f"Scraped at: {data.get('scraped_at')}")
    print(f"Source URL: {data.get('source_url')}")
    
    # Create DataFrame
    df = create_dataframe(data)
    
    if df.empty:
        print("No data to display")
        return
    
    # Apply filters
    filter_kwargs = {}
    if args.min_price:
        filter_kwargs['min_price'] = args.min_price
    if args.max_price:
        filter_kwargs['max_price'] = args.max_price
    if args.processor:
        filter_kwargs['processor'] = args.processor
    if args.min_storage:
        filter_kwargs['min_storage_gb'] = args.min_storage
    if args.min_ram:
        filter_kwargs['min_ram_gb'] = args.min_ram
    if args.screen:
        filter_kwargs['screen_size'] = args.screen
    if args.min_year:
        filter_kwargs['min_year'] = args.min_year
    
    if filter_kwargs:
        df = filter_dataframe(df, **filter_kwargs)
        print(f"\nFiltered to {len(df)} products")
    
    # Display summary
    if args.summary or not filter_kwargs:
        display_summary(df)
    
    # Display DataFrame
    display_dataframe(df, max_rows=args.display)
    
    # Save to CSV if requested
    if args.save_csv:
        df.to_csv(args.save_csv, index=False)
        print(f"\n✓ Saved to {args.save_csv}")


if __name__ == "__main__":
    main()

