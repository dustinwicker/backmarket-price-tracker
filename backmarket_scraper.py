#!/usr/bin/env python3
"""
BackMarket MacBook Pro Price Tracker

Scrapes MacBook Pro prices from BackMarket.com using Selenium
to handle JavaScript-rendered content.
"""

import json
import re
import time
from datetime import datetime
from typing import List, Dict, Optional
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException

try:
    from webdriver_manager.chrome import ChromeDriverManager
    from selenium.webdriver.chrome.service import Service as ChromeService
    WEBDRIVER_MANAGER_AVAILABLE = True
except ImportError:
    WEBDRIVER_MANAGER_AVAILABLE = False


class BackMarketScraper:
    """Scraper for BackMarket MacBook Pro prices."""
    
    def __init__(self, headless: bool = True):
        """
        Initialize the scraper.
        
        :param headless: Run browser in headless mode (no GUI)
        """
        self.headless = headless
        self.driver = None
        self.base_url = "https://www.backmarket.com/en-us/l/apple-macbook/a059fa0c-b88d-4095-b6a2-dcbeb9dd5b33"
    
    def setup_driver(self):
        """Set up Chrome driver with appropriate options."""
        chrome_options = Options()
        
        if self.headless:
            chrome_options.add_argument('--headless=new')  # Use new headless mode
        
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_argument('--disable-web-security')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        # Remove automation indicators
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        # Enable images for better rendering
        prefs = {
            'profile.default_content_setting_values.notifications': 2
        }
        chrome_options.add_experimental_option('prefs', prefs)
        
        try:
            if WEBDRIVER_MANAGER_AVAILABLE:
                # Use webdriver-manager to automatically handle ChromeDriver
                service = ChromeService(ChromeDriverManager().install())
                self.driver = webdriver.Chrome(service=service, options=chrome_options)
                print("✓ Chrome driver initialized (using webdriver-manager)")
            else:
                # Fallback to system ChromeDriver
                self.driver = webdriver.Chrome(options=chrome_options)
                print("✓ Chrome driver initialized (using system ChromeDriver)")
            
            # Remove webdriver property to avoid detection
            self.driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
                'source': '''
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    })
                '''
            })
            
            self.driver.set_page_load_timeout(60)
        except Exception as e:
            print(f"Error initializing Chrome driver: {e}")
            print("\nOptions:")
            print("  1. Install webdriver-manager: pip install webdriver-manager")
            print("  2. Install ChromeDriver manually:")
            print("     brew install chromedriver  # on macOS")
            print("     Or download from: https://chromedriver.chromium.org/")
            raise
    
    def close(self):
        """Close the browser driver."""
        if self.driver:
            self.driver.quit()
            print("✓ Browser closed")
    
    def scrape_macbook_prices(self, max_pages: int = 3, extract_all_conditions: bool = True, m1_plus_only: bool = True) -> List[Dict]:
        """
        Scrape MacBook Pro prices from BackMarket.
        
        :param max_pages: Maximum number of pages to scrape
        :return: List of product dictionaries
        """
        if not self.driver:
            self.setup_driver()
        
        print(f"\nFetching MacBook Pro listings from BackMarket...")
        print(f"URL: {self.base_url}\n")
        
        try:
            self.driver.get(self.base_url)
            
            # Wait for page to load
            print("Waiting for page to load...")
            time.sleep(10)  # Give JavaScript more time to render
            
            # Check if page loaded successfully
            page_text = self.driver.find_element(By.TAG_NAME, 'body').text
            if 'not available' in page_text.lower() or 'sorry' in page_text.lower():
                print("⚠️  Page may be blocking automated access")
                print("   Trying to handle cookies/consent...")
                
                # Try to accept cookies if there's a consent dialog
                try:
                    consent_buttons = self.driver.find_elements(By.XPATH, 
                        '//button[contains(text(), "Accept") or contains(text(), "OK") or contains(text(), "I agree")]')
                    for button in consent_buttons:
                        try:
                            button.click()
                            time.sleep(2)
                            break
                        except:
                            continue
                except:
                    pass
            
            # Scroll to trigger lazy loading
            print("Scrolling to load products...")
            for i in range(5):
                scroll_position = (i + 1) * 800
                self.driver.execute_script(f'window.scrollTo(0, {scroll_position});')
                time.sleep(2)
            
            # Scroll to bottom
            self.driver.execute_script('window.scrollTo(0, document.body.scrollHeight);')
            time.sleep(4)
            
            # Scroll back up a bit
            self.driver.execute_script('window.scrollTo(0, document.body.scrollHeight/2);')
            time.sleep(2)
            
            # Try to find product listings
            products = []
            
            # First, try to find product links directly
            print("Looking for product links...")
            product_links = self.driver.find_elements(By.CSS_SELECTOR, "a[href*='/p/']")
            
            if product_links and len(product_links) > 5:
                print(f"✓ Found {len(product_links)} product links")
                # Get parent containers for each link
                product_elements = []
                seen_urls = set()
                
                for link in product_links:
                    try:
                        url = link.get_attribute('href')
                        if url and url not in seen_urls:
                            seen_urls.add(url)
                            # Try to find parent container
                            try:
                                parent = link.find_element(By.XPATH, './ancestor::*[contains(@class, "card") or contains(@class, "product") or contains(@class, "item")][1]')
                                product_elements.append(parent)
                            except:
                                # Use the link itself if no parent found
                                product_elements.append(link)
                    except:
                        continue
                
                if product_elements:
                    print(f"✓ Extracted {len(product_elements)} product containers from links")
                else:
                    product_elements = []
            else:
                product_elements = []
            
            # If no products found via links, try other selectors
            if not product_elements:
                # Look for product cards - BackMarket likely uses specific class names
                selectors = [
                    "article[data-testid*='product']",
                    "div[data-testid*='product']",
                    "div[data-testid*='card']",
                    "[class*='ProductCard']",
                    "[class*='product-card']",
                    "[class*='ProductItem']",
                    "article",
                ]
                
                for selector in selectors:
                    try:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        if elements and len(elements) > 5 and len(elements) < 200:
                            product_elements = elements
                            print(f"✓ Found {len(elements)} products using selector: {selector}")
                            break
                    except:
                        continue
            
            if not product_elements:
                # Fallback: get page source and look for product data
                print("Trying alternative method: searching page source...")
                page_source = self.driver.page_source
                
                # Look for JSON data in script tags
                products = self._extract_from_page_source(page_source)
                if products:
                    return products
                
                # Save page source for debugging
                with open('backmarket_page_source.html', 'w', encoding='utf-8') as f:
                    f.write(page_source)
                print("Page source saved to backmarket_page_source.html for inspection")
            
            # Extract products with all condition variants from listing page
            page_source = self.driver.page_source
            
            # Extract base products and condition variants by interacting with product cards
            base_products_map = {}  # URL -> base_product
            element_map = {}  # URL -> element (for clicking conditions)
            
            for i, element in enumerate(product_elements[:50], 1):  # Limit to first 50
                try:
                    # Extract base product info
                    base_product = self._extract_base_product_info(element, i)
                    if base_product and base_product.get('url'):
                        url_key = base_product['url'].split('?')[0]  # Remove query params
                        if url_key not in base_products_map:
                            base_products_map[url_key] = base_product
                            element_map[url_key] = element
                except Exception as e:
                    print(f"Error extracting base product {i}: {e}")
                    continue
            
            print(f"Extracted {len(base_products_map)} base products from DOM")
            
            # Extract all variants directly from the listing page (don't visit individual pages)
            # This avoids Cloudflare blocking and is faster
            print(f"\n📦 Extracting all variants from listing page...")
            
            # First, try to extract from page source JSON (most comprehensive)
            try:
                json_products = self._extract_from_page_source(page_source)
                if json_products and len(json_products) > len(base_products_map):
                    print(f"  ✓ Found {len(json_products)} products in page JSON")
                    # Debug: show sample product structure
                    if json_products:
                        try:
                            sample = json_products[0]
                            if isinstance(sample, dict):
                                print(f"  Sample JSON product keys: {list(sample.keys())[:10]}")
                                print(f"  Sample title: {str(sample.get('title', sample.get('name', 'N/A')))[:60]}")
                                print(f"  Sample URL: {str(sample.get('url', sample.get('href', 'N/A')))[:60]}")
                        except Exception as e:
                            print(f"  ⚠️  Error showing sample: {e}")
                    # Filter out non-dict items
                    valid_products = [p for p in json_products if isinstance(p, dict)]
                    products.extend(valid_products)
            except Exception as e:
                print(f"  ⚠️  Error extracting from JSON: {e}")
                import traceback
                traceback.print_exc()
            else:
                # Extract variants by interacting with product cards on listing page
                for i, (url_key, base_product) in enumerate(base_products_map.items(), 1):
                    try:
                        element = element_map.get(url_key)
                        if not element:
                            continue
                            
                        print(f"[{i}/{len(base_products_map)}] Processing: {base_product.get('title', 'Unknown')[:60]}")
                        
                        # Extract condition variants by clicking buttons on the card
                        condition_variants = self._extract_condition_variants(element, base_product)
                        
                        if condition_variants:
                            products.extend(condition_variants)
                            print(f"    ✓ Found {len(condition_variants)} condition variants")
                        else:
                            # Try to extract from HTML context around this product
                            variants_from_html = self._extract_conditions_from_html(page_source, base_product['url'], base_product)
                            if variants_from_html and len(variants_from_html) > 1:
                                products.extend(variants_from_html)
                                print(f"    ✓ Found {len(variants_from_html)} variants from HTML context")
                            else:
                                # Fallback: use base product
                                products.append(base_product)
                                print(f"    ⚠️  No variants found, using base product")
                                
                    except Exception as e:
                        print(f"    ❌ Error processing product: {e}")
                        products.append(base_product)
                        continue
            
            # Filter for M1+ processors if requested
            if m1_plus_only:
                m1_plus_keywords = ['M1', 'M2', 'M3', 'M4', 'M5', 'Apple Silicon']
                original_count = len(products)
                filtered_products = []
                for p in products:
                    try:
                        if not isinstance(p, dict):
                            continue
                        # Check multiple fields for M1+ indicators
                        processor = str(p.get('processor', '') or '').upper()
                        title = str(p.get('title', '') or '').upper()
                        url = str(p.get('url', '') or '').upper()
                        name = str(p.get('name', '') or '').upper()
                        description = str(p.get('description', '') or '').upper()
                        
                        # Check if any M1+ keyword appears in any field
                        if any(keyword in processor or keyword in title or keyword in url or 
                               keyword in name or keyword in description
                               for keyword in m1_plus_keywords):
                            filtered_products.append(p)
                    except Exception as e:
                        # Skip products that cause errors
                        continue
                
                products = filtered_products
                if original_count != len(products):
                    print(f"  Filtered to {len(products)} M1+ MacBooks (removed {original_count - len(products)} Intel-based)")
            
            # Final check: ensure we have condition variants for all products
            # Group by base URL and check coverage
            from collections import defaultdict
            url_groups = defaultdict(list)
            for p in products:
                if p.get('url'):
                    base_url = p['url'].split('?')[0]
                    url_groups[base_url].append(p)
            
            # For products with no conditions, try one more extraction pass
            products_without_conditions = []
            products_with_conditions = []
            
            for p in products:
                if p.get('condition') and p['condition'] != 'Not specified':
                    products_with_conditions.append(p)
                else:
                    products_without_conditions.append(p)
            
            if products_without_conditions:
                print(f"  ⚠️  {len(products_without_conditions)} products still missing conditions, attempting additional extraction...")
                # Re-extract conditions for products missing them with enhanced method
                page_source = self.driver.page_source
                
                # Prioritize the 6 target models the user is interested in
                target_keywords = ['2022', '2021', '2023', 'M2', 'M3', 'M1 Pro']
                
                for p in products_without_conditions:
                    if p.get('url'):
                        # Try enhanced extraction
                        additional_variants = self._extract_all_conditions_from_large_context(
                            page_source, p['url'], p
                        )
                        
                        if additional_variants:
                            # Replace the product without condition with variants
                            if p in products:
                                products.remove(p)
                            products.extend(additional_variants)
                            print(f"    ✓ Extracted {len(additional_variants)} variants for {p.get('title', 'Unknown')[:50]}")
                        else:
                            # If still no variants, try visiting the product page directly
                            # (even though it might be blocked, worth a try)
                            try:
                                page_variants = self._extract_conditions_from_product_page(p['url'], p)
                                if page_variants and len(page_variants) > 1:
                                    if p in products:
                                        products.remove(p)
                                    products.extend(page_variants)
                                    print(f"    ✓ Extracted {len(page_variants)} variants from product page for {p.get('title', 'Unknown')[:50]}")
                            except:
                                pass
            
            print(f"\n✓ Successfully scraped {len(products)} products")
            return products
            
        except TimeoutException:
            print("Error: Page load timeout")
            return []
        except Exception as e:
            print(f"Error scraping: {e}")
            return []
    
    def _extract_product_with_conditions(self, element, index: int) -> List[Dict]:
        """
        Extract product information including all condition variants.
        Each condition (Fair, Good, Excellent, Premium) is a separate product.
        
        :param element: Product card element
        :param index: Product index for logging
        :return: List of product dictionaries (one per condition variant)
        """
        variants = []
        
        try:
            # First, extract base product info (title, specs, etc.)
            base_product = self._extract_base_product_info(element, index)
            
            if not base_product:
                # Fallback: try old extraction method
                base_product = self._extract_product_info(element, index)
                if base_product:
                    variants.append(base_product)
                return variants
            
            # Now extract all condition variants with their prices
            condition_variants = self._extract_condition_variants(element, base_product)
            
            if condition_variants:
                variants.extend(condition_variants)
            else:
                # If no condition variants found, use the base product
                # (might be a single-condition listing)
                if base_product.get('price'):
                    variants.append(base_product)
                elif base_product.get('title'):
                    # Even without price, include it (price might be in condition variants)
                    variants.append(base_product)
        
        except Exception as e:
            print(f"  Error extracting product {index} with conditions: {e}")
            import traceback
            traceback.print_exc()
        
        return variants
    
    def _extract_base_product_info(self, element, index: int) -> Optional[Dict]:
        """Extract base product information (title, specs) without condition-specific data."""
        product = {}
        
        try:
            # Get all text from element first
            element_text = element.text.strip()
            
            # Try to get link FIRST (needed for URL-based spec extraction)
            try:
                link_elem = element.find_element(By.CSS_SELECTOR, 'a[href]')
                href = link_elem.get_attribute('href')
                if href and '/p/' in href:
                    if href.startswith('/'):
                        product['url'] = f"https://www.backmarket.com{href}"
                    else:
                        product['url'] = href
            except:
                pass
            
            # Try to get title - look for h2, h3, or text that looks like a title
            title_selectors = [
                'h2', 'h3', 'h4',
                '[class*="title"]', 
                '[class*="name"]',
                '[data-testid*="title"]',
                '[data-testid*="name"]',
            ]
            for selector in title_selectors:
                try:
                    title_elem = element.find_element(By.CSS_SELECTOR, selector)
                    title_text = title_elem.text.strip()
                    if title_text and len(title_text) > 5:
                        product['title'] = title_text
                        break
                except:
                    continue
            
            # If no title found, use first line of text
            if not product.get('title') and element_text:
                lines = [l.strip() for l in element_text.split('\n') if l.strip()]
                if lines:
                    product['title'] = lines[0][:100]  # First non-empty line
            
            # Extract specifications from text - be more thorough
            specs_text = element_text
            
            # Storage (SSD/HDD) - look for patterns like "128 GB", "256 GB SSD", "1 TB"
            storage_patterns = [
                r'(\d+)\s*(GB|TB)\s*(?:SSD|HDD|storage|of storage)',
                r'SSD[:\s]+(\d+)\s*(GB|TB)',
                r'(\d+)\s*(GB|TB)(?=\s*(?:SSD|HDD|storage|$))',
            ]
            for pattern in storage_patterns:
                matches = re.findall(pattern, specs_text, re.I)
                if matches:
                    # Get the largest storage value (usually the main one)
                    storage_values = []
                    for match in matches:
                        size = int(match[0])
                        unit = match[1].upper()
                        if unit == 'TB':
                            size = size * 1000  # Convert to GB for comparison
                        storage_values.append((size, match[0], match[1]))
                    
                    if storage_values:
                        largest = max(storage_values, key=lambda x: x[0])
                        product['storage'] = f"{largest[1]} {largest[2]}"
                        break
            
            # RAM/Memory - look for patterns like "8 GB RAM", "16GB Memory"
            ram_patterns = [
                r'(\d+)\s*GB\s*(?:RAM|Memory|memory|of RAM)',
                r'RAM[:\s]+(\d+)\s*GB',
                r'(\d+)\s*GB(?=\s*(?:RAM|Memory|DDR|$))',
            ]
            for pattern in ram_patterns:
                matches = re.findall(pattern, specs_text, re.I)
                if matches:
                    # Get the RAM value (usually there's only one)
                    ram_value = matches[0] if isinstance(matches[0], str) else matches[0][0] if isinstance(matches[0], tuple) else str(matches[0])
                    product['ram'] = f"{ram_value} GB RAM"
                    break
            
            # Processor/CPU - look for Core i5, i7, M1, M2, etc.
            processor_patterns = [
                r'(Core\s+i[3579]|Core\s+i[3579]\s+\d+[^\s]*)',
                r'(M\d+\s*(?:Pro|Max|Ultra|Plus)?)',
                r'(Apple\s+M\d+)',
                r'(Intel\s+Core[^\n]{0,40})',
                r'(Apple\s+Silicon)',
            ]
            for pattern in processor_patterns:
                match = re.search(pattern, specs_text, re.I)
                if match:
                    product['processor'] = match.group(1).strip()
                    break
            
            # Also check URL for specs (BackMarket URLs often contain specs)
            # URLs are like: "macbook-pro-2021-16-inch-m1-max-10-core-and-24-core-gpu-32gb-ram-ssd-512gb"
            # URL extraction is more reliable for full specs, so always check URL even if we found something in text
            if product.get('url'):
                url_specs = product['url'].lower()
                
                # Always re-extract processor from URL - URLs have the most complete information
                url_proc_match = re.search(r'(m\d+(?:-pro|-max|-ultra)?)(?:-(\d+)-core)?(?:-and-(\d+)-core-gpu)?', url_specs)
                if url_proc_match:
                    base_proc = url_proc_match.group(1).replace('-', ' ').title()
                    cpu_cores = url_proc_match.group(2)
                    gpu_cores = url_proc_match.group(3)
                    
                    if cpu_cores and gpu_cores:
                        # URL has full details - always use them
                        product['processor'] = f"Apple {base_proc} {cpu_cores}-core - {gpu_cores}-core GPU"
                    elif cpu_cores:
                        product['processor'] = f"Apple {base_proc} {cpu_cores}-core"
                    elif not product.get('processor'):
                        product['processor'] = f"Apple {base_proc}"
                
                # Extract RAM from URL (patterns: "8gb-ram", "16gb-ram", "32gb-ram", "36gb-ram")
                if not product.get('ram'):
                    # First try explicit "Xgb-ram" pattern (most reliable)
                    ram_match = re.search(r'(\d+)gb-ram', url_specs)
                    if ram_match:
                        product['ram'] = f"{ram_match.group(1)} GB RAM"
                    else:
                        # Try pattern like "8gb-ssd" where the number before "gb-ssd" might be RAM
                        # But be careful - need to distinguish RAM from storage
                        # Pattern: "m3-pro-12-core-and-18-core-gpu-36gb-ram-ssd-1000gb"
                        # We want the number before "gb-ram" or before "gb-ssd" if it's clearly RAM
                        ram_before_ssd = re.search(r'gpu-(\d+)gb-ssd', url_specs)
                        if ram_before_ssd:
                            # The number after "gpu-" and before "gb-ssd" is RAM
                            product['ram'] = f"{ram_before_ssd.group(1)} GB RAM"
                        else:
                            # Try pattern: "core-gpu-(\d+)gb-ram" or similar
                            ram_after_gpu = re.search(r'(?:gpu|core)[-_](\d+)gb-ram', url_specs)
                            if ram_after_gpu:
                                product['ram'] = f"{ram_after_gpu.group(1)} GB RAM"
                
                # Extract storage from URL (patterns: "ssd-128gb", "ssd-256gb", "ssd-512gb", "ssd-128-gb", "128-gb")
                if not product.get('storage'):
                    # Try "ssd-128gb" or "ssd-128-gb" pattern first
                    storage_match = re.search(r'ssd-(\d+)-?(gb|tb)', url_specs)
                    if storage_match:
                        size = storage_match.group(1)
                        unit = storage_match.group(2).upper()
                        product['storage'] = f"{size} {unit}"
                    else:
                        # Try pattern like "128-gb" or "256-gb" near the end (before UUID)
                        storage_match = re.search(r'(\d+)-(gb|tb)(?=/[a-f0-9-]{8,})', url_specs)
                        if storage_match:
                            size = storage_match.group(1)
                            unit = storage_match.group(2).upper()
                            product['storage'] = f"{size} {unit}"
                
                # Extract processor from URL if not found in text
                # URLs often have full processor details like "m3-pro-12-core-and-18-core-gpu"
                if not product.get('processor'):
                    # Try to get full processor string with core counts
                    # Pattern: "m3-pro-12-core-and-18-core-gpu" -> "Apple M3 Pro 12-core - 18-core GPU"
                    full_proc_match = re.search(r'(m\d+(?:-pro|-max|-ultra)?)(?:-(\d+)-core)?(?:-and-(\d+)-core-gpu)?', url_specs)
                    if full_proc_match:
                        base_proc = full_proc_match.group(1).replace('-', ' ').title()
                        cpu_cores = full_proc_match.group(2)
                        gpu_cores = full_proc_match.group(3)
                        
                        if cpu_cores and gpu_cores:
                            product['processor'] = f"Apple {base_proc} {cpu_cores}-core - {gpu_cores}-core GPU"
                        elif cpu_cores:
                            product['processor'] = f"Apple {base_proc} {cpu_cores}-core"
                        else:
                            product['processor'] = f"Apple {base_proc}"
                    else:
                        # Fallback: just get M-series base
                        m_processor = re.search(r'(m\d+(?:-pro|-max|-ultra)?)', url_specs)
                        if m_processor:
                            proc = m_processor.group(1).replace('-', ' ').title()
                            product['processor'] = f"Apple {proc}"
                    # Look for Core i5, i7, etc.
                    if not product.get('processor') and 'core-i' in url_specs:
                        core_match = re.search(r'core-i([3579]\d*)', url_specs)
                        if core_match:
                            product['processor'] = f"Core i{core_match.group(1)}"
            
            # Screen size
            screen_match = re.search(r'(\d+(?:\.\d+)?)\s*["\']?\s*(?:inch|"|\')', specs_text, re.I)
            if screen_match:
                product['screen_size'] = f"{screen_match.group(1)}\""
            
            # Year/Model
            year_match = re.search(r'(20\d{2})', specs_text)
            if year_match:
                product['year'] = year_match.group(1)
            
            # Color - look for color mentions in text
            color_keywords = ['Space Gray', 'Silver', 'Gold', 'Rose Gold', 'Space Grey', 'Midnight', 'Starlight', 'Blue', 'Black', 'White']
            color_patterns = [
                r'(Space\s+Gray|Space\s+Grey)',
                r'(Silver|Gold|Rose\s+Gold)',
                r'(Midnight|Starlight)',
                r'\b(Blue|Black|White)\b',
            ]
            for pattern in color_patterns:
                match = re.search(pattern, specs_text, re.I)
                if match:
                    product['color'] = match.group(1)
                    break
            
            # Extract color from URL if not found in text
            if not product.get('color') and product.get('url'):
                url_specs = product['url'].lower()
                color_url_patterns = [
                    r'(space-gray|space-grey)',
                    r'(silver|gold|rose-gold)',
                    r'(midnight|starlight)',
                    r'\b(blue|black|white)\b',
                ]
                for pattern in color_url_patterns:
                    match = re.search(pattern, url_specs)
                    if match:
                        color = match.group(1).replace('-', ' ').title()
                        product['color'] = color
                        break
            
            # Only return if we have at least title
            if product.get('title'):
                return product
            
        except Exception as e:
            print(f"  Error extracting base product {index}: {e}")
        
        return None
    
    def _extract_condition_variants(self, element, base_product: Dict) -> List[Dict]:
        """
        Extract all condition variants (Fair, Good, Excellent, Premium) from a product card.
        Each variant has its own price.
        
        :param element: Product card element
        :param base_product: Base product info (title, specs, etc.)
        :return: List of product dictionaries, one per condition variant
        """
        variants = []
        condition_keywords = ['Fair', 'Good', 'Excellent', 'Premium']
        
        try:
            element_text = element.text.strip()
            
            # Strategy 1: Try clicking condition buttons/tabs to reveal prices
            # This is the most reliable method
            try:
                # Look for buttons, divs, or spans that might be condition selectors
                selectors = [
                    'button',
                    '[role="button"]',
                    '[class*="condition"]',
                    '[class*="grade"]',
                    '[data-testid*="condition"]',
                ]
                
                condition_elements = []
                for selector in selectors:
                    try:
                        elems = element.find_elements(By.CSS_SELECTOR, selector)
                        for elem in elems:
                            elem_text = elem.text.strip()
                            for condition in condition_keywords:
                                if condition.lower() in elem_text.lower() and elem_text:
                                    condition_elements.append((condition, elem))
                    except:
                        continue
                
                # If we found condition elements, try clicking each
                if condition_elements:
                    # Get initial price before clicking
                    initial_price = None
                    price_elem = None
                    try:
                        price_selectors = ['[class*="price"]', '[data-testid*="price"]', '*[class*="Price"]']
                        for ps in price_selectors:
                            try:
                                price_elem = element.find_element(By.CSS_SELECTOR, ps)
                                initial_price = self._parse_price(price_elem.text)
                                break
                            except:
                                continue
                    except:
                        pass
                    
                    for condition, cond_elem in condition_elements:
                        try:
                            # Scroll element into view
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", cond_elem)
                            time.sleep(0.3)
                            
                            # Click the condition element
                            self.driver.execute_script("arguments[0].click();", cond_elem)
                            time.sleep(0.8)  # Wait for price to update
                            
                            # Extract price from the updated element
                            variant = base_product.copy()
                            variant['condition'] = condition
                            
                            # Look for updated price
                            updated_price = None
                            try:
                                if price_elem:
                                    updated_price = self._parse_price(price_elem.text)
                                else:
                                    # Try to find price element again
                                    for ps in price_selectors:
                                        try:
                                            pe = element.find_element(By.CSS_SELECTOR, ps)
                                            updated_price = self._parse_price(pe.text)
                                            break
                                        except:
                                            continue
                            except:
                                pass
                            
                            # Also check element text
                            updated_text = element.text
                            price_match = re.search(r'\$[\d,]+\.?\d*', updated_text)
                            if price_match:
                                parsed_price = self._parse_price(price_match.group(0))
                                if not updated_price or updated_price != parsed_price:
                                    updated_price = parsed_price
                            
                            if updated_price:
                                variant['price'] = updated_price
                                variant['price_text'] = f"${updated_price:,.2f}"
                                variants.append(variant)
                        except Exception as e:
                            # If clicking fails, continue to next condition
                            continue
            except Exception as e:
                pass
            
            # Strategy 2: Look for condition text with prices in the element text
            # Pattern: "Fair $XXX", "Good $YYY", etc.
            if not variants:
                for condition in condition_keywords:
                    # Look for condition followed by price (within reasonable distance)
                    pattern = rf'{condition}[^\$]*?(\$[\d,]+\.?\d*)'
                    matches = re.findall(pattern, element_text, re.I | re.DOTALL)
                    if matches:
                        variant = base_product.copy()
                        variant['condition'] = condition
                        variant['price'] = self._parse_price(matches[0])
                        variant['price_text'] = matches[0]
                        variants.append(variant)
            
            # Strategy 3: Look for all prices and try to match with conditions
            # This is a fallback if conditions aren't clearly associated with prices
            if not variants:
                # Find all prices in the element
                all_prices = re.findall(r'\$[\d,]+\.?\d*', element_text)
                # Find all condition mentions
                found_conditions = []
                for condition in condition_keywords:
                    if condition in element_text:
                        found_conditions.append(condition)
                
                # If we have multiple prices and conditions, create variants
                if len(all_prices) >= len(found_conditions) and found_conditions:
                    # Sort prices (usually conditions are ordered: Fair < Good < Excellent < Premium)
                    prices_sorted = sorted([self._parse_price(p) for p in all_prices if self._parse_price(p)])
                    for i, condition in enumerate(found_conditions):
                        if i < len(prices_sorted):
                            variant = base_product.copy()
                            variant['condition'] = condition
                            variant['price'] = prices_sorted[i]
                            variant['price_text'] = f"${prices_sorted[i]:,.2f}"
                            variants.append(variant)
        
        except Exception as e:
            print(f"  Error extracting condition variants: {e}")
        
        return variants
    
    def _extract_all_variants_from_product_page(self, product_url: str, base_product: Dict) -> List[Dict]:
        """
        Visit a product page and extract ALL available variants.
        This includes all combinations of:
        - Conditions (Fair, Good, Excellent, Premium)
        - Colors (Silver, Space Black, Space Gray, etc.)
        - RAM/Storage configurations
        
        :param product_url: URL of the product page
        :param base_product: Base product info to use as template
        :return: List of product dictionaries, one per unique combination
        """
        all_variants = []
        condition_keywords = ['Fair', 'Good', 'Excellent', 'Premium']
        color_keywords = ['Silver', 'Space Black', 'Space Gray', 'Space Grey', 'Gold', 'Rose Gold', 'Midnight', 'Starlight', 'Blue', 'Black', 'White']
        color_keywords_extended = color_keywords  # For use in the function
        
        try:
            print(f"    Visiting product page: {base_product.get('title', 'Unknown')[:50]}")
            
            # Navigate to product page
            base_url = product_url.split('?')[0]  # Remove query params
            self.driver.get(base_url)
            time.sleep(8)  # Wait longer for page to fully load, especially for dynamic content
            
            # Wait for page to be interactive
            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.TAG_NAME, 'body'))
                )
            except:
                pass
            
            # Scroll to ensure all content loads
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);")
            time.sleep(2)
            self.driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(1)
            
            # Get page source for analysis
            page_source = self.driver.page_source
            page_text = self.driver.find_element(By.TAG_NAME, 'body').text
            
            # Debug: Save page source for inspection (first product only)
            if not hasattr(self, '_debug_page_saved'):
                try:
                    with open('product_page_debug.html', 'w', encoding='utf-8') as f:
                        f.write(page_source)
                    print(f"      💾 Saved page source to product_page_debug.html for inspection")
                    self._debug_page_saved = True
                except:
                    pass
            
            # Strategy 1: Look for condition, color, RAM, and storage selectors/buttons
            # Try to find all available combinations by interacting with the page
            
            # Find condition buttons/tabs - try multiple strategies
            condition_elements = []
            
            # Strategy 0: Try to find any clickable elements that might be condition selectors
            # Look for common patterns in BackMarket's UI
            try:
                # Try finding tabs or buttons with condition-like text
                all_clickables = self.driver.find_elements(By.CSS_SELECTOR, 'button, [role="button"], [class*="tab"], [class*="option"], [class*="selector"]')
                for elem in all_clickables:
                    try:
                        elem_text = elem.text.strip()
                        elem_aria = elem.get_attribute('aria-label') or ''
                        elem_class = elem.get_attribute('class') or ''
                        for condition in condition_keywords:
                            if (condition.lower() in elem_text.lower() or 
                                condition.lower() in elem_aria.lower() or
                                condition.lower() in elem_class.lower()):
                                if elem.is_displayed() and elem.is_enabled():
                                    if not any(ce[0] == condition for ce in condition_elements):
                                        condition_elements.append((condition, elem))
                    except:
                        continue
            except:
                pass
            
            # Strategy 1: Try XPath selectors
            for condition in condition_keywords:
                try:
                    selectors = [
                        f'//button[contains(text(), "{condition}")]',
                        f'//*[contains(@class, "condition") and contains(text(), "{condition}")]',
                        f'//*[contains(@aria-label, "{condition}")]',
                        f'//*[@data-testid and contains(text(), "{condition}")]',
                        f'//*[contains(@data-qa, "{condition.lower()}")]',
                        f'//*[@role="button" and contains(text(), "{condition}")]',
                        f'//*[contains(@class, "grade") and contains(text(), "{condition}")]',
                    ]
                    
                    for selector in selectors:
                        try:
                            elements = self.driver.find_elements(By.XPATH, selector)
                            for elem in elements:
                                elem_text = elem.text.strip()
                                elem_aria = elem.get_attribute('aria-label') or ''
                                if (condition.lower() in elem_text.lower() or condition.lower() in elem_aria.lower()) and (elem_text or elem_aria):
                                    if not any(ce[0] == condition for ce in condition_elements):
                                        condition_elements.append((condition, elem))
                                    break
                            if condition_elements:
                                break
                        except:
                            continue
                except:
                    continue
            
            # Strategy 2: Try CSS selectors for common patterns
            if not condition_elements:
                try:
                    css_selectors = [
                        'button[class*="condition"]',
                        'button[class*="grade"]',
                        'button[class*="quality"]',
                        '[data-qa*="condition"]',
                        '[data-qa*="grade"]',
                        '[data-testid*="condition"]',
                        '[data-testid*="grade"]',
                        '[role="button"][class*="condition"]',
                        '[role="tab"][class*="condition"]',
                        'div[class*="condition"][role="button"]',
                        'div[class*="grade"][role="button"]',
                        '[class*="variant"][class*="condition"]',
                        '[class*="option"][class*="condition"]',
                    ]
                    for css_sel in css_selectors:
                        try:
                            buttons = self.driver.find_elements(By.CSS_SELECTOR, css_sel)
                            for btn in buttons:
                                try:
                                    if not btn.is_displayed():
                                        continue
                                    btn_text = btn.text.strip()
                                    btn_aria = btn.get_attribute('aria-label') or ''
                                    btn_data = btn.get_attribute('data-qa') or btn.get_attribute('data-testid') or ''
                                    for condition in condition_keywords:
                                        if (condition.lower() in btn_text.lower() or 
                                            condition.lower() in btn_aria.lower() or
                                            condition.lower() in btn_data.lower()):
                                            if not any(ce[0] == condition for ce in condition_elements):
                                                condition_elements.append((condition, btn))
                                except:
                                    continue
                        except:
                            continue
                except:
                    pass
            
            # Strategy 3: Look for condition text in the page and find nearby clickable elements
            if not condition_elements:
                try:
                    # Find all condition mentions in the page
                    for condition in condition_keywords:
                        if condition.lower() in page_text.lower():
                            # Try to find elements near condition text using JavaScript
                            try:
                                # Find elements containing condition text
                                js_script = f"""
                                var elements = document.querySelectorAll('*');
                                var results = [];
                                for (var i = 0; i < elements.length; i++) {{
                                    var text = elements[i].textContent || elements[i].innerText || '';
                                    if (text.toLowerCase().includes('{condition.lower()}') && 
                                        (elements[i].tagName === 'BUTTON' || 
                                         elements[i].getAttribute('role') === 'button' ||
                                         elements[i].onclick ||
                                         elements[i].classList.contains('clickable'))) {{
                                        results.push(elements[i]);
                                    }}
                                }}
                                return results;
                                """
                                elements = self.driver.execute_script(js_script)
                                for elem in elements[:5]:  # Limit to first 5 matches
                                    try:
                                        web_elem = self.driver.find_element(By.XPATH, f"//*[contains(text(), '{condition}')]")
                                        # Find parent button or clickable element
                                        parent = web_elem.find_element(By.XPATH, "./ancestor::button | ./ancestor::*[@role='button'] | ./ancestor::*[contains(@class, 'clickable')]")
                                        if parent and parent.is_displayed():
                                            if not any(ce[0] == condition for ce in condition_elements):
                                                condition_elements.append((condition, parent))
                                    except:
                                        continue
                            except:
                                pass
                except:
                    pass
            
            # Find color buttons/selectors - try multiple strategies
            color_elements = []
            # Also check for "Space Black" which the user mentioned
            color_keywords_extended = color_keywords + ['Space Black']
            
            # Strategy 0: Find any clickable elements that might be color selectors
            try:
                all_clickables = self.driver.find_elements(By.CSS_SELECTOR, 
                    'button, [role="button"], [class*="swatch"], [class*="color"], [class*="variant"]')
                for elem in all_clickables:
                    try:
                        elem_text = elem.text.strip()
                        elem_aria = elem.get_attribute('aria-label') or ''
                        elem_class = elem.get_attribute('class') or ''
                        elem_title = elem.get_attribute('title') or ''
                        for color in color_keywords_extended:
                            if (color.lower() in elem_text.lower() or 
                                color.lower() in elem_aria.lower() or
                                color.lower() in elem_class.lower() or
                                color.lower() in elem_title.lower()):
                                if elem.is_displayed() and elem.is_enabled():
                                    if not any(ce[0] == color for ce in color_elements):
                                        color_elements.append((color, elem))
                    except:
                        continue
            except:
                pass
            
            # Strategy 1: Try XPath selectors
            for color in color_keywords_extended:
                try:
                    selectors = [
                        f'//button[contains(text(), "{color}")]',
                        f'//*[contains(@class, "color") and contains(text(), "{color}")]',
                        f'//*[contains(@aria-label, "{color}")]',
                        f'//*[@data-testid and contains(text(), "{color}")]',
                        f'//*[contains(@class, "swatch") and contains(@aria-label, "{color}")]',
                        f'//*[@role="button" and contains(text(), "{color}")]',
                    ]
                    
                    for selector in selectors:
                        try:
                            elements = self.driver.find_elements(By.XPATH, selector)
                            for elem in elements:
                                elem_text = elem.text.strip()
                                elem_aria = elem.get_attribute('aria-label') or ''
                                # Check text or aria-label
                                if (color.lower() in elem_text.lower() or color.lower() in elem_aria.lower()) and (elem_text or elem_aria):
                                    # Avoid duplicates
                                    if not any(ce[0] == color for ce in color_elements):
                                        color_elements.append((color, elem))
                                    break
                            if color_elements:
                                break
                        except:
                            continue
                except:
                    continue
            
            # If we found condition and/or color elements, try clicking combinations
            # First, try clicking each condition to see what options become available
            if condition_elements:
                print(f"      Found {len(condition_elements)} condition options")
                
                for condition, cond_elem in condition_elements:
                    try:
                        # Click condition
                        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", cond_elem)
                        time.sleep(0.5)
                        self.driver.execute_script("arguments[0].click();", cond_elem)
                        time.sleep(2)  # Wait for page to update
                        
                        # After clicking condition, check what colors are now available
                        current_text = self.driver.find_element(By.TAG_NAME, 'body').text
                        current_source = self.driver.page_source
                        
                        # Re-check for color options (they might change based on condition)
                        available_colors = []
                        for color in color_keywords_extended:
                            try:
                                if color.lower() in current_text.lower() or color.lower() in current_source.lower():
                                    # Check if color button is clickable/available
                                    try:
                                        color_selectors = [
                                            f'//button[contains(text(), "{color}")]',
                                            f'//*[contains(@class, "color") and contains(text(), "{color}")]',
                                            f'//*[contains(@aria-label, "{color}")]',
                                        ]
                                        for selector in color_selectors:
                                            try:
                                                elems = self.driver.find_elements(By.XPATH, selector)
                                                for elem in elems:
                                                    # Check if element is visible/enabled
                                                    if elem.is_displayed() and elem.is_enabled():
                                                        available_colors.append((color, elem))
                                                        break
                                                if available_colors:
                                                    break
                                            except:
                                                continue
                                    except:
                                        # If we can't find button, but color is mentioned, include it
                                        if color not in [c[0] for c in available_colors]:
                                            available_colors.append((color, None))
                            except:
                                continue
                        
                        # If no specific color buttons found, check text for color mentions
                        if not available_colors:
                            for color in color_keywords_extended:
                                if color.lower() in current_text.lower():
                                    available_colors.append((color, None))
                        
                        # Extract price for this condition
                        price = None
                        price_selectors = [
                            '[class*="price"]',
                            '[data-testid*="price"]',
                            '*[class*="Price"]',
                            'span[class*="amount"]',
                        ]
                        
                        for selector in price_selectors:
                            try:
                                price_elems = self.driver.find_elements(By.CSS_SELECTOR, selector)
                                for pe in price_elems:
                                    pt = pe.text.strip()
                                    if '$' in pt:
                                        price = self._parse_price(pt)
                                        if price:
                                            break
                                if price:
                                    break
                            except:
                                continue
                        
                        if not price:
                            price_match = re.search(r'\$[\d,]+\.?\d*', current_text)
                            if price_match:
                                price = self._parse_price(price_match.group(0))
                        
                        # Extract RAM and storage for this condition
                        ram_match = re.search(r'(\d+)\s*GB\s*RAM', current_text, re.I)
                        ram = f"{ram_match.group(1)} GB RAM" if ram_match else base_product.get('ram')
                        
                        storage_match = re.search(r'(\d+)\s*(GB|TB)\s*(?:SSD|storage)', current_text, re.I)
                        storage = f"{storage_match.group(1)} {storage_match.group(2).upper()}" if storage_match else base_product.get('storage')
                        
                        # Create variants for each available color (or one variant if no colors)
                        if available_colors:
                            print(f"        Condition '{condition}': Found {len(available_colors)} color options: {[c[0] for c in available_colors]}")
                            for color, color_elem in available_colors:
                                try:
                                    # Click color if element exists to get updated price/specs
                                    if color_elem:
                                        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", color_elem)
                                        time.sleep(0.3)
                                        self.driver.execute_script("arguments[0].click();", color_elem)
                                        time.sleep(1.5)  # Wait for price/specs to update
                                        
                                        # Re-extract price (might change with color)
                                        updated_text = self.driver.find_element(By.TAG_NAME, 'body').text
                                        updated_price_match = re.search(r'\$[\d,]+\.?\d*', updated_text)
                                        if updated_price_match:
                                            price = self._parse_price(updated_price_match.group(0))
                                        
                                        # Re-extract RAM/storage (might change with color)
                                        updated_ram_match = re.search(r'(\d+)\s*GB\s*RAM', updated_text, re.I)
                                        if updated_ram_match:
                                            ram = f"{updated_ram_match.group(1)} GB RAM"
                                        
                                        updated_storage_match = re.search(r'(\d+)\s*(GB|TB)\s*(?:SSD|storage)', updated_text, re.I)
                                        if updated_storage_match:
                                            storage = f"{updated_storage_match.group(1)} {updated_storage_match.group(2).upper()}"
                                    
                                    variant = base_product.copy()
                                    variant['condition'] = condition
                                    variant['color'] = color
                                    variant['price'] = price
                                    variant['price_text'] = f"${price:,.2f}" if price else None
                                    if ram:
                                        variant['ram'] = ram
                                    if storage:
                                        variant['storage'] = storage
                                    if price:
                                        all_variants.append(variant)
                                except Exception as e:
                                    # If color click fails, still create variant with color name
                                    variant = base_product.copy()
                                    variant['condition'] = condition
                                    variant['color'] = color
                                    variant['price'] = price
                                    variant['price_text'] = f"${price:,.2f}" if price else None
                                    if ram:
                                        variant['ram'] = ram
                                    if storage:
                                        variant['storage'] = storage
                                    if price:
                                        all_variants.append(variant)
                                    continue
                        else:
                            # No colors found, just create variant with condition
                            variant = base_product.copy()
                            variant['condition'] = condition
                            variant['price'] = price
                            variant['price_text'] = f"${price:,.2f}" if price else None
                            if ram:
                                variant['ram'] = ram
                            if storage:
                                variant['storage'] = storage
                            if price:
                                all_variants.append(variant)
                                
                    except Exception as e:
                        print(f"        Error processing {condition}: {e}")
                        continue
            elif color_elements:
                # If we only have color elements (no conditions), try each color
                print(f"      Found {len(color_elements)} color options (no conditions)")
                for color, color_elem in color_elements:
                    try:
                        if color_elem:
                            self.driver.execute_script("arguments[0].click();", color_elem)
                            time.sleep(1)
                        
                        current_text = self.driver.find_element(By.TAG_NAME, 'body').text
                        price_match = re.search(r'\$[\d,]+\.?\d*', current_text)
                        
                        variant = base_product.copy()
                        variant['color'] = color
                        if price_match:
                            variant['price'] = self._parse_price(price_match.group(0))
                            variant['price_text'] = price_match.group(0)
                            all_variants.append(variant)
                    except:
                        continue
            
            # Debug: Print what we found
            if not condition_elements and not color_elements:
                print(f"      ⚠️  No condition or color buttons found. Trying alternative extraction...")
            
            # Debug: If no buttons found, try to find them differently
            if not condition_elements and not color_elements:
                print(f"      ⚠️  No condition or color buttons found via selectors. Trying page text analysis...")
                # Try to find conditions/colors mentioned in page text
                if any(c.lower() in page_text.lower() for c in condition_keywords):
                    print(f"        Conditions mentioned in text, but no clickable buttons found")
                if any(c.lower() in page_text.lower() for c in color_keywords):
                    print(f"        Colors mentioned in text, but no clickable buttons found")
            
            # Strategy 2: Parse page source for all variant data
            if not all_variants:
                # Look for JSON data in page source that might contain all variants
                json_pattern = r'<script[^>]*type=["\']application/json["\'][^>]*>(.*?)</script>'
                json_matches = re.findall(json_pattern, page_source, re.DOTALL)
                
                for json_str in json_matches:
                    try:
                        data = json.loads(json_str)
                        # Recursively search for variant data
                        variants_data = self._find_variants_in_json(data)
                        if variants_data:
                            for vd in variants_data:
                                variant = base_product.copy()
                                if 'condition' in vd:
                                    variant['condition'] = vd['condition']
                                if 'color' in vd:
                                    variant['color'] = vd['color']
                                if 'price' in vd:
                                    variant['price'] = self._parse_price(str(vd['price']))
                                if 'ram' in vd:
                                    variant['ram'] = str(vd['ram'])
                                if 'storage' in vd:
                                    variant['storage'] = str(vd['storage'])
                                if variant.get('price'):
                                    all_variants.append(variant)
                    except:
                        continue
            
            # Strategy 3: Extract from page text patterns
            if not all_variants:
                # Look for patterns like "Fair - Silver - $XXX" or similar
                for condition in condition_keywords:
                    for color in color_keywords:
                        pattern = rf'{condition}[^\$]*{color}[^\$]*?(\$[\d,]+\.?\d*)'
                        matches = re.findall(pattern, page_text, re.I)
                        if matches:
                            variant = base_product.copy()
                            variant['condition'] = condition
                            variant['color'] = color
                            variant['price'] = self._parse_price(matches[0])
                            variant['price_text'] = matches[0]
                            all_variants.append(variant)
            
            # If still no variants, try to extract just conditions
            if not all_variants:
                for condition in condition_keywords:
                    pattern = rf'{condition}[^\$]*?(\$[\d,]+\.?\d*)'
                    matches = re.findall(pattern, page_text, re.I)
                    if matches:
                        variant = base_product.copy()
                        variant['condition'] = condition
                        variant['price'] = self._parse_price(matches[0])
                        variant['price_text'] = matches[0]
                        all_variants.append(variant)
        
        except Exception as e:
            print(f"    Error extracting variants from product page: {e}")
            import traceback
            traceback.print_exc()
        
        return all_variants if all_variants else [base_product]
    
    def _find_variants_in_json(self, data, variants=None):
        """Recursively search JSON for variant data (conditions, colors, prices)."""
        if variants is None:
            variants = []
        
        if isinstance(data, dict):
            # Look for variant-like structures
            if 'condition' in data or 'color' in data or ('price' in data and isinstance(data.get('price'), (int, float, str))):
                variants.append(data)
            
            for value in data.values():
                self._find_variants_in_json(value, variants)
        elif isinstance(data, list):
            for item in data:
                self._find_variants_in_json(item, variants)
        
        return variants
    
    def _extract_conditions_from_product_page(self, product_url: str, base_product: Dict) -> List[Dict]:
        """
        Legacy method - redirects to new comprehensive extraction method.
        """
        return self._extract_all_variants_from_product_page(product_url, base_product)
    
    def _extract_conditions_from_html(self, html: str, product_url: str, base_product: Dict) -> List[Dict]:
        """
        Extract condition variants from HTML by finding the product URL and looking for nearby conditions.
        Tries to find ALL condition variants (Fair, Good, Excellent, Premium) for each product.
        
        :param html: Full page HTML
        :param product_url: Product URL to search for
        :param base_product: Base product info
        :return: List of product dictionaries with conditions
        """
        variants = []
        condition_keywords = ['Fair', 'Good', 'Excellent', 'Premium']
        
        try:
            # Find ALL occurrences of this product URL (might appear multiple times for different conditions)
            url_pattern = re.escape(product_url.split('?')[0])  # URL without query params
            url_matches = list(re.finditer(url_pattern, html, re.I))
            
            if not url_matches:
                return [base_product]
            
            # For each URL occurrence, extract nearby condition and price
            found_variants = {}  # condition -> price
            
            for match in url_matches:
                url_pos = match.start()
                
                # Get context around this URL occurrence (larger context)
                context_start = max(0, url_pos - 3000)
                context_end = min(len(html), url_pos + 3000)
                context = html[context_start:context_end]
                
                # Look for condition mentions near this URL
                for condition in condition_keywords:
                    # Find condition mentions in context
                    cond_pattern = rf'\b{condition}\b'
                    cond_matches = list(re.finditer(cond_pattern, context, re.I))
                    
                    if cond_matches:
                        # For each condition match, try to find associated price
                        for cond_match in cond_matches:
                            # Look for price near this condition (within 500 chars)
                            cond_pos = cond_match.start()
                            price_context = context[max(0, cond_pos-500):min(len(context), cond_pos+500)]
                            
                            # Try multiple price patterns
                            price_patterns = [
                                r'\$[\d,]+\.?\d*',
                                r'data-price=["\']([\d,]+\.?\d*)["\']',
                                r'price["\']?\s*[:=]\s*["\']?([\d,]+\.?\d*)',
                                r'["\']price["\']\s*:\s*([\d,]+\.?\d*)',
                            ]
                            
                            for pattern in price_patterns:
                                price_matches = re.findall(pattern, price_context, re.I)
                                for p in price_matches:
                                    if isinstance(p, tuple):
                                        p = p[0]
                                    price_val = self._parse_price(p if p.startswith('$') else f'${p}')
                                    if price_val:
                                        # Store this condition-price pair
                                        if condition not in found_variants or found_variants[condition] != price_val:
                                            found_variants[condition] = price_val
                                        break
            
            # Create variants from found condition-price pairs
            if found_variants:
                for condition, price in found_variants.items():
                    variant = base_product.copy()
                    variant['condition'] = condition
                    variant['price'] = price
                    variant['price_text'] = f"${price:,.2f}"
                    variants.append(variant)
            
            # If we found some but not all conditions, try to find remaining conditions
            # by looking at the entire product card area
            if variants and len(variants) < 4:
                # Get the first URL match and look in a larger area
                first_match = url_matches[0]
                url_pos = first_match.start()
                
                # Much larger context - the entire product card area
                large_context_start = max(0, url_pos - 5000)
                large_context_end = min(len(html), url_pos + 5000)
                large_context = html[large_context_start:large_context_end]
                
                # Find all conditions in this larger area
                all_conditions_in_area = []
                for condition in condition_keywords:
                    if condition in large_context:
                        all_conditions_in_area.append(condition)
                
                # Find all prices in this area
                all_prices_in_area = []
                price_patterns = [r'\$[\d,]+\.?\d*', r'data-price=["\']([\d,]+\.?\d*)["\']']
                for pattern in price_patterns:
                    prices = re.findall(pattern, large_context, re.I)
                    for p in prices:
                        if isinstance(p, tuple):
                            p = p[0]
                        price_val = self._parse_price(p if p.startswith('$') else f'${p}')
                        if price_val and price_val not in all_prices_in_area:
                            all_prices_in_area.append(price_val)
                
                # If we have more conditions than variants, create missing ones
                if len(all_conditions_in_area) > len(variants):
                    existing_conditions = {v['condition'] for v in variants}
                    missing_conditions = [c for c in all_conditions_in_area if c not in existing_conditions]
                    
                    # Sort prices and assign to missing conditions
                    all_prices_in_area = sorted(set(all_prices_in_area))
                    
                    for i, condition in enumerate(missing_conditions):
                        if i < len(all_prices_in_area):
                            variant = base_product.copy()
                            variant['condition'] = condition
                            variant['price'] = all_prices_in_area[i]
                            variant['price_text'] = f"${all_prices_in_area[i]:,.2f}"
                            variants.append(variant)
        
        except Exception as e:
            print(f"  Error extracting conditions from HTML: {e}")
            import traceback
            traceback.print_exc()
        
        return variants if variants else [base_product]
    
    def _extract_conditions_by_clicking(self, element, base_product: Dict) -> List[Dict]:
        """
        Extract all condition variants by clicking condition buttons on a product card.
        This is the most reliable way to get all condition-price combinations.
        
        :param element: Product card element
        :param base_product: Base product info
        :return: List of product dictionaries, one per condition variant
        """
        variants = []
        condition_keywords = ['Fair', 'Good', 'Excellent', 'Premium']
        
        try:
            # Scroll element into view
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'smooth'});", element)
            time.sleep(0.5)
            
            # Find all condition buttons/tabs in this card
            condition_elements = []
            
            # Try multiple selectors
            selectors = [
                'button',
                '[role="button"]',
                '[class*="condition"]',
                '[class*="grade"]',
                '[data-testid*="condition"]',
                'div[class*="tab"]',
                'span[class*="condition"]',
            ]
            
            for selector in selectors:
                try:
                    elems = element.find_elements(By.CSS_SELECTOR, selector)
                    for elem in elems:
                        elem_text = elem.text.strip()
                        for condition in condition_keywords:
                            if condition.lower() in elem_text.lower() and elem_text:
                                # Check if we already have this condition
                                if not any(ce[0] == condition for ce in condition_elements):
                                    condition_elements.append((condition, elem))
                except:
                    continue
            
            # If we found condition elements, click each and extract price
            if condition_elements:
                print(f"    Found {len(condition_elements)} condition buttons for {base_product.get('title', 'Unknown')[:40]}")
                
                for condition, cond_elem in condition_elements:
                    try:
                        # Click the condition element
                        self.driver.execute_script("arguments[0].click();", cond_elem)
                        time.sleep(1)  # Wait for price to update
                        
                        # Extract updated price from the element
                        variant = base_product.copy()
                        variant['condition'] = condition
                        
                        # Look for price in the element
                        updated_text = element.text
                        price_match = re.search(r'\$[\d,]+\.?\d*', updated_text)
                        if price_match:
                            variant['price'] = self._parse_price(price_match.group(0))
                            variant['price_text'] = price_match.group(0)
                            variants.append(variant)
                        else:
                            # Try to find price element directly
                            try:
                                price_selectors = ['[class*="price"]', '[data-testid*="price"]', '*[class*="Price"]']
                                for ps in price_selectors:
                                    try:
                                        pe = element.find_element(By.CSS_SELECTOR, ps)
                                        price_text = pe.text.strip()
                                        if '$' in price_text:
                                            variant['price'] = self._parse_price(price_text)
                                            variant['price_text'] = price_text
                                            variants.append(variant)
                                            break
                                    except:
                                        continue
                            except:
                                pass
                    except Exception as e:
                        # If clicking fails, continue to next condition
                        continue
            else:
                # No condition buttons found - try to extract from element text
                element_text = element.text
                for condition in condition_keywords:
                    if condition in element_text:
                        # Look for price near this condition
                        pattern = rf'{condition}[^\$]*?(\$[\d,]+\.?\d*)'
                        matches = re.findall(pattern, element_text, re.I | re.DOTALL)
                        if matches:
                            variant = base_product.copy()
                            variant['condition'] = condition
                            variant['price'] = self._parse_price(matches[0])
                            variant['price_text'] = matches[0]
                            variants.append(variant)
        
        except Exception as e:
            print(f"  Error clicking conditions: {e}")
        
        return variants
    
    def _extract_all_conditions_from_large_context(self, html: str, product_url: str, base_product: Dict) -> List[Dict]:
        """
        Extract all 4 conditions (Fair, Good, Excellent, Premium) from a very large HTML context.
        This is a fallback method that searches a wider area around the product URL.
        Enhanced to handle products where conditions might be in different HTML structures.
        """
        variants = []
        condition_keywords = ['Fair', 'Good', 'Excellent', 'Premium']
        
        try:
            # Try multiple URL patterns - with and without query params, partial matches
            url_base = product_url.split('?')[0]
            url_patterns = [
                re.escape(url_base),
                re.escape(url_base.split('/')[-1]),  # Just the product ID part
                url_base.split('/p/')[-1] if '/p/' in url_base else None,  # Product slug
            ]
            url_patterns = [p for p in url_patterns if p]
            
            url_matches = []
            for pattern in url_patterns:
                matches = list(re.finditer(pattern, html, re.I))
                if matches:
                    url_matches.extend(matches)
                    break
            
            if not url_matches:
                # Try searching by product title keywords
                title = base_product.get('title', '')
                if title:
                    # Extract key parts: "MacBook Pro", screen size, year, processor
                    title_parts = []
                    if 'MacBook Pro' in title:
                        title_parts.append('MacBook Pro')
                    screen_match = re.search(r'(\d+)"', title)
                    if screen_match:
                        title_parts.append(screen_match.group(1))
                    year_match = re.search(r'(20\d{2})', title)
                    if year_match:
                        title_parts.append(year_match.group(1))
                    processor = base_product.get('processor', '')
                    if processor:
                        title_parts.append(processor.replace(' ', '-').lower())
                    
                    # Search for these parts together in HTML
                    if len(title_parts) >= 2:
                        search_pattern = '.*'.join([re.escape(p) for p in title_parts[:3]])
                        matches = list(re.finditer(search_pattern, html, re.I))
                        if matches:
                            url_matches = matches
            
            if not url_matches:
                return []
            
            # Use ALL matches and combine contexts
            all_contexts = []
            for match in url_matches:
                url_pos = match.start()
                # Get VERY large context (15k chars)
                large_context_start = max(0, url_pos - 15000)
                large_context_end = min(len(html), url_pos + 15000)
                context = html[large_context_start:large_context_end]
                all_contexts.append(context)
            
            # Combine all contexts
            combined_context = ' '.join(all_contexts)
            
            # Find all condition mentions with their associated prices
            found_conditions = {}
            
            for condition in condition_keywords:
                # Find all occurrences of this condition
                cond_matches = list(re.finditer(rf'\b{condition}\b', combined_context, re.I))
                
                if cond_matches:
                    # For each condition match, try to find associated price
                    for cond_match in cond_matches:
                        cond_pos = cond_match.start()
                        # Look in a window around the condition (larger window)
                        price_window = combined_context[max(0, cond_pos-1200):min(len(combined_context), cond_pos+1200)]
                        
                        # Find prices near this condition - try multiple patterns
                        price_patterns = [
                            r'\$[\d,]+\.?\d*',
                            r'["\']price["\']\s*:\s*([\d,]+\.?\d*)',
                            r'price["\']?\s*[:=]\s*["\']?([\d,]+\.?\d*)',
                            r'amount["\']?\s*[:=]\s*["\']?([\d,]+\.?\d*)',
                            r'value["\']?\s*[:=]\s*["\']?([\d,]+\.?\d*)',
                        ]
                        
                        for pattern in price_patterns:
                            price_matches = re.findall(pattern, price_window, re.I)
                            for p in price_matches:
                                if isinstance(p, tuple):
                                    p = p[0]
                                price_val = self._parse_price(p if p.startswith('$') else f'${p}')
                                if price_val and price_val > 100:  # Reasonable price filter
                                    # Store condition-price pair (keep best/closest price)
                                    if condition not in found_conditions:
                                        found_conditions[condition] = price_val
                                    else:
                                        # Keep the price that's closer to the condition text
                                        found_conditions[condition] = price_val
                                    break
                        if condition in found_conditions:
                            break
            
            # Create variants from found conditions
            for condition, price in found_conditions.items():
                variant = base_product.copy()
                variant['condition'] = condition
                variant['price'] = price
                variant['price_text'] = f"${price:,.2f}"
                variants.append(variant)
            
            # If we still don't have all 4 conditions, try a different strategy:
            # Look for all prices in the entire context and match them to conditions
            if len(variants) < 4:
                # Get ALL unique prices from the combined context
                all_price_matches = re.findall(r'\$[\d,]+\.?\d*', combined_context)
                all_prices = []
                for p in all_price_matches:
                    price_val = self._parse_price(p)
                    if price_val and price_val > 100:  # Reasonable filter
                        all_prices.append(price_val)
                
                all_prices = sorted(set(all_prices))
                existing_conditions = {v['condition'] for v in variants}
                existing_prices = {v['price'] for v in variants}
                
                # Find missing conditions
                missing_conditions = [c for c in condition_keywords if c not in existing_conditions]
                
                # Find available prices (not already used)
                available_prices = [p for p in all_prices if p not in existing_prices]
                
                # If we have exactly the right number of prices for missing conditions
                if len(available_prices) >= len(missing_conditions) and missing_conditions:
                    # Assign prices to conditions (usually Fair < Good < Excellent < Premium)
                    for i, condition in enumerate(missing_conditions):
                        if i < len(available_prices):
                            variant = base_product.copy()
                            variant['condition'] = condition
                            variant['price'] = available_prices[i]
                            variant['price_text'] = f"${available_prices[i]:,.2f}"
                            variants.append(variant)
                elif len(all_prices) >= 4 and not variants:
                    # No conditions found but we have prices - create all 4 conditions
                    # Assume prices are ordered: Fair < Good < Excellent < Premium
                    for i, condition in enumerate(condition_keywords):
                        if i < len(all_prices):
                            variant = base_product.copy()
                            variant['condition'] = condition
                            variant['price'] = all_prices[i]
                            variant['price_text'] = f"${all_prices[i]:,.2f}"
                            variants.append(variant)
        
        except Exception as e:
            print(f"  Error in large context extraction: {e}")
            import traceback
            traceback.print_exc()
        
        return variants
    
    def _extract_product_info(self, element, index: int) -> Optional[Dict]:
        """Extract product information from a product element."""
        product = {}
        
        try:
            # Get all text from element first
            element_text = element.text.strip()
            
            # Try to get link FIRST (needed for URL-based spec extraction)
            try:
                link_elem = element.find_element(By.CSS_SELECTOR, 'a[href]')
                href = link_elem.get_attribute('href')
                if href and '/p/' in href:
                    if href.startswith('/'):
                        product['url'] = f"https://www.backmarket.com{href}"
                    else:
                        product['url'] = href
            except:
                pass
            
            # Try to get title - look for h2, h3, or text that looks like a title
            title_selectors = [
                'h2', 'h3', 'h4',
                '[class*="title"]', 
                '[class*="name"]',
                '[data-testid*="title"]',
                '[data-testid*="name"]',
            ]
            for selector in title_selectors:
                try:
                    title_elem = element.find_element(By.CSS_SELECTOR, selector)
                    title_text = title_elem.text.strip()
                    if title_text and len(title_text) > 5:
                        product['title'] = title_text
                        break
                except:
                    continue
            
            # If no title found, use first line of text
            if not product.get('title') and element_text:
                lines = [l.strip() for l in element_text.split('\n') if l.strip()]
                if lines:
                    product['title'] = lines[0][:100]  # First non-empty line
            
            # Try to get price - look for $ signs
            price_selectors = [
                '[class*="price"]',
                '[data-testid*="price"]',
                'span[class*="Price"]',
                '*[class*="amount"]',
            ]
            for selector in price_selectors:
                try:
                    price_elem = element.find_element(By.CSS_SELECTOR, selector)
                    price_text = price_elem.text.strip()
                    if '$' in price_text:
                        product['price'] = self._parse_price(price_text)
                        product['price_text'] = price_text
                        break
                except:
                    continue
            
            # Also search in element text for price pattern
            if not product.get('price'):
                price_match = re.search(r'\$[\d,]+\.?\d*', element_text)
                if price_match:
                    product['price'] = self._parse_price(price_match.group(0))
                    product['price_text'] = price_match.group(0)
            
            # Try to get condition/grade
            condition_keywords = ['Fair', 'Good', 'Excellent', 'Like New', 'Refurbished', 'Premium']
            condition_selectors = [
                '[class*="condition"]',
                '[class*="grade"]',
                '[class*="quality"]',
                '[data-testid*="condition"]',
                '[data-testid*="grade"]',
            ]
            for selector in condition_selectors:
                try:
                    condition_elem = element.find_element(By.CSS_SELECTOR, selector)
                    condition_text = condition_elem.text.strip()
                    if any(kw in condition_text for kw in condition_keywords):
                        product['condition'] = condition_text
                        break
                except:
                    continue
            
            # Also search in text
            if not product.get('condition'):
                for keyword in condition_keywords:
                    if keyword in element_text:
                        # Extract the condition phrase
                        match = re.search(rf'({keyword}[^\n]*)', element_text, re.I)
                        if match:
                            product['condition'] = match.group(1).strip()[:50]
                            break
            
            # Extract specifications from text - be more thorough
            specs_text = element_text
            
            # Storage (SSD/HDD) - look for patterns like "128 GB", "256 GB SSD", "1 TB"
            storage_patterns = [
                r'(\d+)\s*(GB|TB)\s*(?:SSD|HDD|storage|of storage)',
                r'SSD[:\s]+(\d+)\s*(GB|TB)',
                r'(\d+)\s*(GB|TB)(?=\s*(?:SSD|HDD|storage|$))',
            ]
            for pattern in storage_patterns:
                matches = re.findall(pattern, specs_text, re.I)
                if matches:
                    # Get the largest storage value (usually the main one)
                    storage_values = []
                    for match in matches:
                        size = int(match[0])
                        unit = match[1].upper()
                        if unit == 'TB':
                            size = size * 1000  # Convert to GB for comparison
                        storage_values.append((size, match[0], match[1]))
                    
                    if storage_values:
                        largest = max(storage_values, key=lambda x: x[0])
                        product['storage'] = f"{largest[1]} {largest[2]}"
                        break
            
            # RAM/Memory - look for patterns like "8 GB RAM", "16GB Memory"
            ram_patterns = [
                r'(\d+)\s*GB\s*(?:RAM|Memory|memory|of RAM)',
                r'RAM[:\s]+(\d+)\s*GB',
                r'(\d+)\s*GB(?=\s*(?:RAM|Memory|DDR|$))',
            ]
            for pattern in ram_patterns:
                matches = re.findall(pattern, specs_text, re.I)
                if matches:
                    # Get the RAM value (usually there's only one)
                    ram_value = matches[0] if isinstance(matches[0], str) else matches[0][0] if isinstance(matches[0], tuple) else str(matches[0])
                    product['ram'] = f"{ram_value} GB RAM"
                    break
            
            # Processor/CPU - look for Core i5, i7, M1, M2, etc.
            processor_patterns = [
                r'(Core\s+i[3579]|Core\s+i[3579]\s+\d+[^\s]*)',
                r'(M\d+\s*(?:Pro|Max|Ultra|Plus)?)',
                r'(Apple\s+M\d+)',
                r'(Intel\s+Core[^\n]{0,40})',
                r'(Apple\s+Silicon)',
            ]
            for pattern in processor_patterns:
                match = re.search(pattern, specs_text, re.I)
                if match:
                    product['processor'] = match.group(1).strip()
                    break
            
            # Also check URL for specs (BackMarket URLs often contain specs)
            # URLs are like: "macbook-pro-2021-16-inch-m1-max-10-core-and-24-core-gpu-32gb-ram-ssd-512gb"
            if product.get('url'):
                url_specs = product['url'].lower()
                
                # Extract RAM from URL (patterns: "8gb-ram", "16gb-ram", "32gb-ram", or "8gb-ssd" where 8gb is RAM)
                if not product.get('ram'):
                    # First try explicit "Xgb-ram" pattern
                    ram_match = re.search(r'(\d+)gb-ram', url_specs)
                    if ram_match:
                        product['ram'] = f"{ram_match.group(1)} GB RAM"
                    else:
                        # Try pattern like "8gb-ssd" where the number before "gb-ssd" might be RAM
                        # But we need to be careful - look for pattern before "ssd" that's not part of storage size
                        # Common pattern: "core-i5-8gb-ssd-128-gb" where 8gb is RAM
                        ram_before_ssd = re.search(r'(\d+)gb-ssd-(\d+)', url_specs)
                        if ram_before_ssd:
                            # The first number is likely RAM
                            product['ram'] = f"{ram_before_ssd.group(1)} GB RAM"
                
                # Extract storage from URL (patterns: "ssd-128gb", "ssd-256gb", "ssd-512gb", "ssd-128-gb", "128-gb")
                if not product.get('storage'):
                    # Try "ssd-128gb" or "ssd-128-gb" pattern first
                    storage_match = re.search(r'ssd-(\d+)-?(gb|tb)', url_specs)
                    if storage_match:
                        size = storage_match.group(1)
                        unit = storage_match.group(2).upper()
                        product['storage'] = f"{size} {unit}"
                    else:
                        # Try pattern like "128-gb" or "256-gb" near the end (before UUID)
                        storage_match = re.search(r'(\d+)-(gb|tb)(?=/[a-f0-9-]{8,})', url_specs)
                        if storage_match:
                            size = storage_match.group(1)
                            unit = storage_match.group(2).upper()
                            product['storage'] = f"{size} {unit}"
                
                # Extract processor from URL if not found in text
                # URLs often have full processor details like "m3-pro-12-core-and-18-core-gpu"
                if not product.get('processor'):
                    # Try to get full processor string with core counts
                    # Pattern: "m3-pro-12-core-and-18-core-gpu" -> "Apple M3 Pro 12-core - 18-core GPU"
                    full_proc_match = re.search(r'(m\d+(?:-pro|-max|-ultra)?)(?:-(\d+)-core)?(?:-and-(\d+)-core-gpu)?', url_specs)
                    if full_proc_match:
                        base_proc = full_proc_match.group(1).replace('-', ' ').title()
                        cpu_cores = full_proc_match.group(2)
                        gpu_cores = full_proc_match.group(3)
                        
                        if cpu_cores and gpu_cores:
                            product['processor'] = f"Apple {base_proc} {cpu_cores}-core - {gpu_cores}-core GPU"
                        elif cpu_cores:
                            product['processor'] = f"Apple {base_proc} {cpu_cores}-core"
                        else:
                            product['processor'] = f"Apple {base_proc}"
                    else:
                        # Fallback: just get M-series base
                        m_processor = re.search(r'(m\d+(?:-pro|-max|-ultra)?)', url_specs)
                        if m_processor:
                            proc = m_processor.group(1).replace('-', ' ').title()
                            product['processor'] = f"Apple {proc}"
                    # Look for Core i5, i7, etc.
                    if not product.get('processor') and 'core-i' in url_specs:
                        core_match = re.search(r'core-i([3579]\d*)', url_specs)
                        if core_match:
                            product['processor'] = f"Core i{core_match.group(1)}"
            
            # Screen size
            screen_match = re.search(r'(\d+(?:\.\d+)?)\s*["\']?\s*(?:inch|"|\')', specs_text, re.I)
            if screen_match:
                product['screen_size'] = f"{screen_match.group(1)}\""
            
            # Year/Model
            year_match = re.search(r'(20\d{2})', specs_text)
            if year_match:
                product['year'] = year_match.group(1)
            
            # Only return if we have at least title or price
            if product.get('title') or product.get('price'):
                product['scraped_at'] = datetime.now().isoformat()
                return product
            
        except Exception as e:
            print(f"  Error extracting product {index}: {e}")
        
        return None
    
    def _extract_from_page_source(self, page_source: str) -> List[Dict]:
        """Try to extract product data from page source (JSON in script tags or embedded data)."""
        products = []
        
        # Strategy 1: Look for JSON data in script tags
        json_pattern = r'<script[^>]*type=["\']application/json["\'][^>]*>(.*?)</script>'
        matches = re.findall(json_pattern, page_source, re.DOTALL)
        
        for match in matches:
            try:
                data = json.loads(match)
                # Recursively search for product data
                found = self._find_products_in_json(data)
                if found:
                    products.extend(found)
            except:
                continue
        
        # Strategy 2: Look for window.__INITIAL_STATE__ or similar global variables
        state_patterns = [
            r'window\.__INITIAL_STATE__\s*=\s*({.*?});',
            r'window\.__NEXT_DATA__\s*=\s*({.*?});',
            r'__NEXT_DATA__\s*=\s*({.*?});',
        ]
        
        for pattern in state_patterns:
            matches = re.findall(pattern, page_source, re.DOTALL)
            for match in matches[:1]:  # Just first match
                try:
                    data = json.loads(match)
                    found = self._find_products_in_json(data)
                    if found:
                        products.extend(found)
                        break
                except:
                    continue
        
        # Strategy 3: Look for product data in data attributes or inline JSON
        # Pattern: data-products='[...]' or similar
        data_pattern = r'data-[^=]*products[^=]*=["\'](.*?)["\']'
        matches = re.findall(data_pattern, page_source, re.I | re.DOTALL)
        for match in matches:
            try:
                # Try to decode HTML entities and parse JSON
                import html
                decoded = html.unescape(match)
                data = json.loads(decoded)
                if isinstance(data, list):
                    products.extend(data)
                elif isinstance(data, dict):
                    found = self._find_products_in_json(data)
                    if found:
                        products.extend(found)
            except:
                continue
        
        return products
    
    def _find_products_in_json(self, data, products=None, depth=0):
        """Recursively search JSON for product data."""
        if products is None:
            products = []
        
        # Limit recursion depth to avoid infinite loops
        if depth > 10:
            return products
        
        # Skip primitive types
        if not isinstance(data, (dict, list)):
            return products
        
        if isinstance(data, dict):
            # Look for product-like structures
            # Check if this looks like a product object
            has_product_keys = any(key in data for key in ['title', 'name', 'price', 'product', 'url', 'href', 'id'])
            has_specs = any(key in data for key in ['processor', 'ram', 'storage', 'screen', 'condition'])
            
            if has_product_keys or has_specs:
                # Try to normalize the product structure
                product = {}
                
                # Map common field names - handle None values
                def safe_get(*keys):
                    for key in keys:
                        val = data.get(key)
                        if val is not None and val != '':
                            return str(val) if not isinstance(val, (int, float)) else val
                    return ''
                
                product['title'] = safe_get('title', 'name', 'productName') or ''
                price_val = data.get('price') or data.get('amount') or data.get('priceAmount')
                if price_val is not None:
                    product['price'] = float(price_val) if isinstance(price_val, (int, float, str)) else self._parse_price(str(price_val))
                product['url'] = safe_get('url', 'href', 'link') or ''
                product['condition'] = safe_get('condition', 'grade', 'quality') or ''
                product['processor'] = safe_get('processor', 'cpu', 'chip') or ''
                product['ram'] = safe_get('ram', 'memory') or ''
                product['storage'] = safe_get('storage', 'ssd', 'disk') or ''
                product['color'] = safe_get('color', 'colour') or ''
                product['screen_size'] = safe_get('screenSize', 'screen', 'display') or ''
                product['year'] = safe_get('year', 'modelYear') or ''
                
                # Only add if it has at least a title or URL
                if product.get('title') or product.get('url'):
                    products.append(product)
            
            # Continue searching nested structures
            for value in data.values():
                if isinstance(value, (dict, list)):
                    self._find_products_in_json(value, products, depth + 1)
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, (dict, list)):
                    self._find_products_in_json(item, products, depth + 1)
        
        return products
    
    def _parse_price(self, price_text: str) -> Optional[float]:
        """Extract numeric price from text."""
        # Remove currency symbols, commas, and whitespace
        price_clean = re.sub(r'[^\d.]', '', price_text)
        try:
            return float(price_clean)
        except ValueError:
            return None
    
    def display_products(self, products: List[Dict]):
        """Display scraped products in a readable format."""
        if not products:
            print("\nNo products found.")
            return
        
        print(f"\n{'='*80}")
        print(f"MACBOOK PRO PRICES ON BACKMARKET")
        print(f"{'='*80}")
        print(f"Found {len(products)} listings\n")
        
        # Sort by price if available
        products_with_price = [p for p in products if p.get('price')]
        products_without_price = [p for p in products if not p.get('price')]
        
        products_sorted = sorted(products_with_price, key=lambda x: x.get('price', 0))
        products_sorted.extend(products_without_price)
        
        for i, product in enumerate(products_sorted, 1):
            print(f"{i}. {product.get('title', 'Unknown')}")
            
            if product.get('price'):
                print(f"   💰 Price: ${product['price']:,.2f}")
            elif product.get('price_text'):
                print(f"   💰 Price: {product['price_text']}")
            
            if product.get('condition'):
                print(f"   📦 Condition: {product['condition']}")
            else:
                print(f"   📦 Condition: Not specified")
            
            if product.get('storage'):
                print(f"   💾 Storage: {product['storage']}")
            
            if product.get('ram'):
                print(f"   🧠 RAM: {product['ram']}")
            
            if product.get('processor'):
                print(f"   ⚡ Processor: {product['processor']}")
            
            if product.get('screen_size'):
                print(f"   📺 Screen: {product['screen_size']}")
            
            if product.get('year'):
                print(f"   📅 Year: {product['year']}")
            
            if product.get('color'):
                print(f"   🎨 Color: {product['color']}")
            
            if product.get('url'):
                print(f"   🔗 URL: {product['url']}")
            
            print()
    
    def save_to_json(self, products: List[Dict], filename: str = None):
        """Save scraped data to JSON file."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"backmarket_prices_{timestamp}.json"
        
        data = {
            'scraped_at': datetime.now().isoformat(),
            'source_url': self.base_url,
            'total_products': len(products),
            'products': products
        }
        
        filepath = f"/Users/dustinwicker/projects/backmarket/{filename}"
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        
        print(f"\n✓ Data saved to {filepath}")


def main():
    """Main function."""
    print("="*80)
    print("BACKMARKET MACBOOK PRO PRICE TRACKER")
    print("="*80)
    
    scraper = None
    try:
        # Ask user if they want headless mode
        headless_input = input("\nRun browser in headless mode? (y/n, default y): ").strip().lower()
        headless = headless_input != 'n'
        
        scraper = BackMarketScraper(headless=headless)
        scraper.setup_driver()
        
        # Scrape products
        products = scraper.scrape_macbook_prices()
        
        if products:
            # Display results
            scraper.display_products(products)
            
            # Ask to save
            save_choice = input("\nSave results to JSON file? (y/n): ").strip().lower()
            if save_choice == 'y':
                scraper.save_to_json(products)
            
            # Ask to add to price history
            history_choice = input("\nAdd to price history for tracking? (y/n): ").strip().lower()
            if history_choice == 'y':
                try:
                    from price_tracker import PriceTracker
                    tracker = PriceTracker()
                    tracker.add_scrape(products)
                    print("\n✓ Prices added to history. Run price_tracker.py to view changes.")
                except ImportError:
                    print("Price tracker not available (price_tracker.py not found)")
        else:
            print("\n⚠️  No products found. This could mean:")
            print("  1. The page structure has changed")
            print("  2. BackMarket is blocking automated access")
            print("  3. The selectors need to be updated")
            print("\nCheck backmarket_page_source.html if it was created for debugging.")
    
    except KeyboardInterrupt:
        print("\n\nScraping interrupted by user")
    except Exception as e:
        print(f"\nError: {e}")
    finally:
        if scraper:
            scraper.close()


if __name__ == "__main__":
    main()

