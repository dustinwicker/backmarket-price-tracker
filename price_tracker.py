#!/usr/bin/env python3
"""
Price Tracker - Compare prices over time and set alerts
"""

import json
import os
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path


class PriceTracker:
    """Track and compare prices over time."""
    
    def __init__(self, data_dir: str = None):
        """
        Initialize price tracker.
        
        :param data_dir: Directory to store price history files
        """
        if data_dir is None:
            data_dir = "/Users/dustinwicker/projects/backmarket/data"
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.history_file = self.data_dir / "price_history.json"
    
    def load_history(self) -> Dict:
        """Load price history from file."""
        if self.history_file.exists():
            try:
                with open(self.history_file, 'r') as f:
                    return json.load(f)
            except:
                pass
        return {'products': {}}
    
    def save_history(self, history: Dict):
        """Save price history to file."""
        with open(self.history_file, 'w') as f:
            json.dump(history, f, indent=2)
    
    def add_scrape(self, products: List[Dict]):
        """
        Add a new scrape to price history.
        
        :param products: List of products from scraper
        """
        history = self.load_history()
        
        scrape_timestamp = datetime.now().isoformat()
        
        for product in products:
            # Create a unique key for each product (using title + key specs)
            product_key = self._get_product_key(product)
            
            if product_key not in history['products']:
                history['products'][product_key] = {
                    'title': product.get('title', 'Unknown'),
                    'url': product.get('url', ''),
                    'price_history': []
                }
            
            # Add price point if price is available
            if product.get('price'):
                price_point = {
                    'timestamp': scrape_timestamp,
                    'price': product['price'],
                    'condition': product.get('condition', ''),
                    'storage': product.get('storage', ''),
                    'ram': product.get('ram', '')
                }
                history['products'][product_key]['price_history'].append(price_point)
        
        self.save_history(history)
        print(f"✓ Added {len(products)} products to price history")
    
    def _get_product_key(self, product: Dict) -> str:
        """Generate a unique key for a product."""
        # Use title + storage + RAM to create unique key
        key_parts = [product.get('title', 'unknown')]
        if product.get('storage'):
            key_parts.append(product['storage'])
        if product.get('ram'):
            key_parts.append(product['ram'])
        return ' | '.join(key_parts)
    
    def compare_prices(self, days: int = 7) -> List[Dict]:
        """
        Compare current prices with prices from N days ago.
        
        :param days: Number of days to look back
        :return: List of products with price changes
        """
        history = self.load_history()
        changes = []
        
        cutoff_date = datetime.now().timestamp() - (days * 24 * 60 * 60)
        
        for product_key, product_data in history['products'].items():
            price_history = product_data.get('price_history', [])
            if len(price_history) < 2:
                continue
            
            # Get most recent price
            latest = price_history[-1]
            latest_price = latest.get('price')
            latest_timestamp = latest.get('timestamp')
            
            # Find price from N days ago
            old_price = None
            for price_point in reversed(price_history[:-1]):
                try:
                    point_time = datetime.fromisoformat(price_point['timestamp']).timestamp()
                    if point_time < cutoff_date:
                        old_price = price_point.get('price')
                        break
                except:
                    continue
            
            if old_price and latest_price:
                price_change = latest_price - old_price
                percent_change = (price_change / old_price) * 100
                
                changes.append({
                    'title': product_data['title'],
                    'url': product_data.get('url', ''),
                    'old_price': old_price,
                    'current_price': latest_price,
                    'change': price_change,
                    'percent_change': percent_change,
                    'latest_timestamp': latest_timestamp
                })
        
        # Sort by absolute price change
        changes.sort(key=lambda x: abs(x['change']), reverse=True)
        return changes
    
    def display_price_changes(self, days: int = 7):
        """Display price changes over the last N days."""
        changes = self.compare_prices(days)
        
        if not changes:
            print(f"\nNo price history found for the last {days} days.")
            return
        
        print(f"\n{'='*80}")
        print(f"PRICE CHANGES (Last {days} days)")
        print(f"{'='*80}\n")
        
        for change in changes[:20]:  # Show top 20
            title = change['title'][:60]  # Truncate long titles
            print(f"{title}")
            print(f"  Old Price:    ${change['old_price']:,.2f}")
            print(f"  Current:      ${change['current_price']:,.2f}")
            
            if change['change'] < 0:
                print(f"  📉 Decreased: ${abs(change['change']):,.2f} ({abs(change['percent_change']):.1f}%)")
            else:
                print(f"  📈 Increased: ${change['change']:,.2f} ({change['percent_change']:.1f}%)")
            
            if change['url']:
                print(f"  🔗 {change['url']}")
            print()
    
    def find_best_deals(self, min_discount_percent: float = 10) -> List[Dict]:
        """
        Find products with significant price drops.
        
        :param min_discount_percent: Minimum discount percentage to show
        :return: List of deals
        """
        changes = self.compare_prices(days=30)  # Look back 30 days
        
        deals = [
            c for c in changes 
            if c['percent_change'] < -min_discount_percent
        ]
        
        deals.sort(key=lambda x: x['percent_change'])  # Most discounted first
        
        return deals
    
    def display_deals(self, min_discount_percent: float = 10):
        """Display best deals (products with significant price drops)."""
        deals = self.find_best_deals(min_discount_percent)
        
        if not deals:
            print(f"\nNo deals found with {min_discount_percent}%+ discount in the last 30 days.")
            return
        
        print(f"\n{'='*80}")
        print(f"BEST DEALS (≥{min_discount_percent}% discount)")
        print(f"{'='*80}\n")
        
        for deal in deals[:10]:  # Top 10 deals
            title = deal['title'][:60]
            discount = abs(deal['percent_change'])
            savings = abs(deal['change'])
            
            print(f"🎯 {title}")
            print(f"   Was: ${deal['old_price']:,.2f} → Now: ${deal['current_price']:,.2f}")
            print(f"   💰 Save ${savings:,.2f} ({discount:.1f}% off)")
            if deal['url']:
                print(f"   🔗 {deal['url']}")
            print()


def main():
    """Main function for price tracking."""
    tracker = PriceTracker()
    
    print("="*80)
    print("BACKMARKET PRICE TRACKER")
    print("="*80)
    print("\n1. View price changes (last 7 days)")
    print("2. View best deals (30 days)")
    print("3. Exit")
    
    choice = input("\nEnter choice (1-3): ").strip()
    
    if choice == '1':
        days = input("Number of days to look back (default 7): ").strip()
        days = int(days) if days.isdigit() else 7
        tracker.display_price_changes(days)
    
    elif choice == '2':
        min_discount = input("Minimum discount % (default 10): ").strip()
        min_discount = float(min_discount) if min_discount.replace('.', '').isdigit() else 10
        tracker.display_deals(min_discount)
    
    elif choice == '3':
        print("Goodbye!")
    else:
        print("Invalid choice")


if __name__ == "__main__":
    main()

