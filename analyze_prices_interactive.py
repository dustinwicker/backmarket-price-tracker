#!/usr/bin/env python3
"""
Interactive version of analyze_prices.py for use in Python/IPython terminals.

Usage in Python:
    from analyze_prices_interactive import load_dataframe, show_all_columns
    df = load_dataframe()
    show_all_columns()  # Display all columns
    print(df.head())
"""

import json
from pathlib import Path
from typing import Optional
import pandas as pd


def show_all_columns(max_cols=None, max_colwidth=None, max_rows=None):
    """
    Configure pandas to display all columns.
    
    Usage:
        show_all_columns()  # Show all columns, default width
        show_all_columns(max_colwidth=100)  # Show all columns with wider display
        show_all_columns(max_rows=100)  # Show more rows
    
    :param max_cols: Maximum number of columns to display (None = all)
    :param max_colwidth: Maximum column width in characters (None = no limit)
    :param max_rows: Maximum number of rows to display (None = all)
    """
    pd.set_option('display.max_columns', max_cols)
    pd.set_option('display.max_colwidth', max_colwidth)
    pd.set_option('display.width', None)  # Auto-detect terminal width
    pd.set_option('display.max_rows', max_rows)
    print("✓ Pandas display options updated - all columns will be shown")


def reset_display_options():
    """Reset pandas display options to defaults."""
    pd.reset_option('display.max_columns')
    pd.reset_option('display.max_colwidth')
    pd.reset_option('display.width')
    pd.reset_option('display.max_rows')
    print("✓ Pandas display options reset to defaults")


def load_json_file(filepath: Optional[str] = None, search_dir: Optional[str] = None) -> dict:
    """
    Load the most recent JSON file or a specified file.
    
    :param filepath: Optional path to specific JSON file
    :param search_dir: Optional directory to search for JSON files
    :return: Dictionary containing scraped data
    """
    if filepath:
        json_path = Path(filepath)
        if not json_path.exists():
            raise FileNotFoundError(f"File not found: {filepath}")
    else:
        # Try multiple locations to find JSON files
        search_dirs = []
        if search_dir:
            search_dirs.append(Path(search_dir))
        else:
            # Default: current directory and backmarket project directory
            search_dirs.append(Path('.'))
            # Try the backmarket project directory
            try:
                backmarket_dir = Path(__file__).parent if '__file__' in globals() else Path('.')
                search_dirs.append(backmarket_dir)
            except:
                pass
            # Also try common locations
            if Path('../backmarket').exists():
                search_dirs.append(Path('../backmarket'))
            if Path('backmarket').exists():
                search_dirs.append(Path('backmarket'))
            # Try absolute path
            abs_backmarket = Path('/Users/dustinwicker/projects/backmarket')
            if abs_backmarket.exists():
                search_dirs.append(abs_backmarket)
        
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
            raise FileNotFoundError(
                f"No JSON files found. Searched in: {[str(d) for d in search_dirs]}\n"
                "Specify filepath or search_dir parameter."
            )
        
        # Get the most recent file across all directories
        json_path = max(json_files, key=lambda p: p.stat().st_mtime)
        print(f"Loading: {json_path}")
    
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


def load_dataframe(filepath: Optional[str] = None, search_dir: Optional[str] = None) -> pd.DataFrame:
    """
    Convenience function to load JSON and create DataFrame in one call.
    
    Usage:
        df = load_dataframe()
        df = load_dataframe(filepath='/path/to/file.json')
        df = load_dataframe(search_dir='/Users/dustinwicker/projects/backmarket')
    
    :param filepath: Optional path to specific JSON file
    :param search_dir: Optional directory to search for JSON files
    :return: pandas DataFrame
    """
    data = load_json_file(filepath, search_dir)
    return create_dataframe(data)


# For interactive use
if __name__ == "__main__":
    import sys
    
    try:
        # Try to load from backmarket directory
        df = load_dataframe(search_dir='/Users/dustinwicker/projects/backmarket')
        print(f"\n✓ Loaded DataFrame with {len(df)} products")
        print(f"\nColumns: {', '.join(df.columns.tolist())}")
        
        # Show all columns by default
        show_all_columns()
        
        print(f"\nFirst few rows:")
        print(df.head())
        print(f"\nDataFrame available as 'df' variable")
        print(f"\nTip: Use show_all_columns() to see all columns when displaying DataFrames")
    except Exception as e:
        print(f"Error: {e}")
        print("\nUsage examples:")
        print("  df = load_dataframe()")
        print("  df = load_dataframe(filepath='/path/to/file.json')")
        print("  df = load_dataframe(search_dir='/Users/dustinwicker/projects/backmarket')")
        print("  show_all_columns()  # Display all columns")

