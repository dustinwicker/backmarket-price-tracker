# BackMarket MacBook Pro Price Tracker

A comprehensive web scraper and price tracking tool for MacBook Pro listings on BackMarket.com. This tool visits individual product pages to extract all available combinations of conditions, colors, RAM, storage, and prices.

## Features

### 🎯 Comprehensive Data Extraction
- **Visits individual product pages** to capture all available combinations
- **Extracts all condition variants**: Fair, Good, Excellent, Premium
- **Extracts all color options**: Silver, Space Black, Space Gray, Gold, Midnight, Starlight, etc.
- **Full processor details**: Includes core counts (e.g., "Apple M3 Pro 12-core - 18-core GPU")
- **Accurate RAM/storage extraction**: Parses from URLs and page content (e.g., 36 GB RAM, 1000 GB storage)
- **Filters for M1+ processors**: Only scrapes Apple Silicon MacBooks (M1, M2, M3, M4, etc.)

### 📊 Data Analysis
- **Interactive DataFrame analysis**: Load scraped data into pandas for analysis
- **Price history tracking**: Track price changes over time
- **JSON export**: Save all data with timestamps for historical analysis

### 🔧 Technical Features
- **Selenium-based scraping**: Handles JavaScript-rendered content
- **Automatic ChromeDriver management**: Uses `webdriver-manager` for easy setup
- **Robust error handling**: Continues scraping even if individual products fail
- **Headless mode support**: Run without opening browser windows

## Installation

### Prerequisites

1. **Python 3.8+**
2. **Chrome browser** installed on your system
3. **Git** (for cloning the repository)

### Setup

1. **Clone the repository** (or navigate to the project directory):
   ```bash
   cd /Users/dustinwicker/projects/backmarket
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

   Or install manually:
   ```bash
   pip install selenium webdriver-manager pandas
   ```

3. **ChromeDriver** will be automatically downloaded by `webdriver-manager` on first run.

## Usage

### Basic Scraping

Run the scraper to collect current MacBook Pro prices:

```bash
python backmarket_scraper.py
```

The script will:
1. Ask if you want headless mode (default: yes)
2. Ask if you want to scrape M1+ only (default: yes)
3. Navigate to BackMarket and extract product information
4. Visit each product page individually to get all combinations
5. Display results in the terminal
6. Optionally save to JSON file
7. Optionally add to price history

### Interactive Data Analysis

Load scraped data into a pandas DataFrame for interactive analysis:

```bash
python3 << 'PYTHON_SCRIPT'
from analyze_prices_interactive import load_dataframe, show_all_columns

# Load the data
df = load_dataframe('macbook_prices.json')  # or latest file

# Show all columns
show_all_columns()

# Display basic info
print(f"DataFrame loaded: {len(df)} products")
print(f"\nColumns: {', '.join(df.columns.tolist())}")
print(f"\nFirst few rows:")
print(df.head(10))
PYTHON_SCRIPT
```

Or use in an interactive Python/IPython session:

```python
from analyze_prices_interactive import load_dataframe, show_all_columns

df = load_dataframe()  # Loads latest JSON file
show_all_columns()

# Now you can analyze the data
df.info()
df.describe()

# Filter by condition
excellent = df[df['condition'] == 'Excellent']

# Filter by color
space_black = df[df['color'] == 'Space Black']

# Filter by processor
m3_pro = df[df['processor'].str.contains('M3 Pro', na=False)]

# Find best deals
best_price = df.nsmallest(10, 'price')
```

### Price History Tracking

Track price changes over time:

```bash
python price_tracker.py
```

This will show:
- Price changes over the last N days
- Best deals (products with significant price drops)
- Price history for specific products

## Project Structure

```
backmarket/
├── backmarket_scraper.py      # Main scraper script
├── analyze_prices_interactive.py  # Interactive DataFrame loader
├── analyze_prices.py          # Price analysis utilities
├── price_tracker.py           # Price history tracking
├── requirements.txt           # Python dependencies
├── README.md                  # This file
├── data/
│   └── price_history.json     # Historical price data
└── backmarket_prices_*.json   # Scraped data files (timestamped)
```

## Output Format

### JSON Structure

Each scraped file (`backmarket_prices_YYYYMMDD_HHMMSS.json`) contains:

```json
{
  "scraped_at": "2025-01-05T14:30:00",
  "source_url": "https://www.backmarket.com/...",
  "total_products": 150,
  "products": [
    {
      "title": "MacBook Pro 16\" 2023 - Apple M3 Pro 12-core - 18-core GPU",
      "url": "https://www.backmarket.com/...",
      "price": 2133.99,
      "price_text": "$2,133.99",
      "condition": "Excellent",
      "color": "Silver",
      "ram": "36 GB RAM",
      "storage": "1000 GB",
      "processor": "Apple M3 Pro 12-core - 18-core GPU",
      "screen_size": "16\"",
      "year": "2023",
      "scraped_at": "2025-01-05T14:30:00"
    }
  ]
}
```

### DataFrame Columns

When loaded into pandas, the data includes:
- `title`: Product title
- `url`: Product URL
- `price`: Numeric price
- `price_text`: Formatted price string
- `condition`: Fair, Good, Excellent, or Premium
- `color`: Silver, Space Black, Space Gray, etc.
- `ram`: RAM specification (e.g., "36 GB RAM")
- `storage`: Storage specification (e.g., "1000 GB")
- `processor`: Full processor details
- `screen_size`: Screen size (e.g., "16\"")
- `year`: Model year
- `scraped_at`: Timestamp

## Example Use Cases

### Find Best Deals

```python
df = load_dataframe()
show_all_columns()

# Find cheapest M3 Pro 16" in Excellent condition
m3_pro_16 = df[
    (df['processor'].str.contains('M3 Pro', na=False)) &
    (df['screen_size'] == '16"') &
    (df['condition'] == 'Excellent')
]
best_deal = m3_pro_16.nsmallest(1, 'price')
print(best_deal[['title', 'price', 'color', 'ram', 'storage']])
```

### Compare Prices by Condition

```python
df = load_dataframe()

# Group by condition and get average prices
avg_prices = df.groupby('condition')['price'].agg(['mean', 'min', 'max'])
print(avg_prices)
```

### Find Specific Configuration

```python
df = load_dataframe()

# Find M3 Pro 16" with 36 GB RAM, 1000 GB storage, Space Black
target = df[
    (df['processor'].str.contains('M3 Pro', na=False)) &
    (df['ram'] == '36 GB RAM') &
    (df['storage'] == '1000 GB') &
    (df['color'] == 'Space Black')
]
print(target[['condition', 'price', 'url']])
```

## Configuration

### Scraper Options

Edit `backmarket_scraper.py` to customize:

- **Base URL**: Change `self.base_url` to scrape different product categories
- **Headless mode**: Set default in `__init__` or pass when creating scraper
- **M1+ filter**: Modify the filter logic in `scrape_macbook_prices()`
- **Product limit**: Change `product_elements[:50]` to scrape more/fewer products

### Analysis Options

Edit `analyze_prices_interactive.py` to customize:

- **Default JSON file**: Change default filename in `load_dataframe()`
- **Display options**: Modify `show_all_columns()` parameters

## Troubleshooting

### No Products Found

1. **Check if page loaded**: Look for `backmarket_page_source.html` in the directory
2. **Run in non-headless mode**: See what's happening in the browser
   ```bash
   python backmarket_scraper.py
   # Answer 'n' to headless mode question
   ```
3. **Check selectors**: BackMarket may have changed their HTML structure
4. **Check network**: Ensure you can access BackMarket.com

### ChromeDriver Issues

If you see ChromeDriver errors:

1. **Use webdriver-manager** (recommended): Already included in requirements.txt
2. **Manual installation**:
   ```bash
   brew install chromedriver  # macOS
   ```
3. **Check Chrome version**: Ensure ChromeDriver matches your Chrome version

### Missing Condition/Color Data

If products are missing condition or color information:

1. **Check product pages**: The scraper visits each page individually
2. **Verify selectors**: Condition/color buttons may have changed
3. **Check debug output**: Look for "Found X condition options" messages
4. **Run in non-headless mode**: See if buttons are being clicked

### Memory Issues

If scraping many products causes memory issues:

1. **Reduce product limit**: Change `product_elements[:50]` to a smaller number
2. **Process in batches**: Modify the scraper to save intermediate results
3. **Close browser tabs**: Ensure the scraper properly closes the browser

## Limitations

- **Rate limiting**: Be respectful with scraping frequency to avoid being blocked
- **Page structure changes**: BackMarket may update their HTML, requiring selector updates
- **Dynamic content**: Some content may load slowly, requiring wait time adjustments
- **Terms of Service**: Check BackMarket's ToS before heavy usage

## Contributing

Contributions are welcome! Areas for improvement:

- Additional product categories (MacBook Air, iMac, etc.)
- Price alert notifications
- Web dashboard for viewing data
- Automated daily scraping
- Better error recovery

## License

This project is for personal/educational use. Please respect BackMarket's Terms of Service when using this scraper.

## Acknowledgments

- Built with [Selenium](https://www.selenium.dev/)
- Uses [webdriver-manager](https://github.com/SergeyPirogov/webdriver_manager) for ChromeDriver management
- Data analysis powered by [pandas](https://pandas.pydata.org/)

## Changelog

### Recent Updates

- **2025-01-05**: Added individual product page visits to capture all combinations
- **2025-01-05**: Added color extraction (Silver, Space Black, etc.)
- **2025-01-05**: Improved processor extraction with full core details
- **2025-01-05**: Enhanced RAM/storage extraction from URLs
- **2025-01-05**: Added interactive DataFrame analysis tools

---

**Note**: This tool is for personal use and educational purposes. Always respect website terms of service and use responsibly.
