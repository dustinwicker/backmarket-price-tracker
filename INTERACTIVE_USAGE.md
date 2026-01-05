# How to Use analyze_prices_interactive.py

## Method 1: Import in Python Terminal (Recommended)

```bash
# Start Python terminal
cd /Users/dustinwicker/projects/backmarket
python3
```

Then in Python:
```python
# Import the functions
from analyze_prices_interactive import load_dataframe, show_all_columns, reset_display_options

# Load the most recent JSON file automatically
df = load_dataframe()

# Configure pandas to show all columns
show_all_columns()

# View the data
print(df.head())
print(df.info())
print(df.describe())

# Filter and analyze
df[df['condition'] == 'Excellent']
df[df['processor'].str.contains('M3', na=False)]
df.groupby('condition')['price'].mean()
```

## Method 2: Run with Interactive Flag

```bash
cd /Users/dustinwicker/projects/backmarket
python3 -i analyze_prices_interactive.py
```

This will:
- Load the DataFrame automatically
- Set display options
- Leave you in an interactive Python session with `df` already available

## Method 3: Use in IPython/Jupyter

```python
%run analyze_prices_interactive.py
# or
exec(open('analyze_prices_interactive.py').read())
```

## Useful Commands

```python
# Load specific file
df = load_dataframe(filepath='/path/to/backmarket_prices_20250105_123456.json')

# Show all columns with custom width
show_all_columns(max_colwidth=100, max_rows=50)

# Reset display options
reset_display_options()

# Filter by condition
excellent = df[df['condition'] == 'Excellent']

# Filter by processor
m3_models = df[df['processor'].str.contains('M3', na=False)]

# Group by condition and get average prices
df.groupby('condition')['price'].mean()

# Sort by price
df.sort_values('price')

# Find specific models
df[df['title'].str.contains('MacBook Pro 14"', na=False)]
```

