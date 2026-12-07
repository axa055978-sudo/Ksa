#!/usr/bin/env python3
"""
وفّر - نظام سحب الأسعار التلقائي
Waffir - Automated Price Scraping System

Scrapes real prices from Saudi e-commerce and delivery apps.
Runs via GitHub Actions every 6 hours.
"""

import json
import re
import sys
import os
from datetime import datetime, timezone
from pathlib import Path

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("Installing dependencies...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install",
                          "requests", "beautifulsoup4", "lxml", "--quiet"])
    import requests
    from bs4 import BeautifulSoup


# ============================================================
# CONFIG
# ============================================================

DATA_DIR = Path(__file__).parent.parent / "data"
PRICES_FILE = DATA_DIR / "prices.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "ar-SA,ar;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# Products to track with their search URLs/identifiers per store
PRODUCTS = {
    # ========== ELECTRONICS ==========
    "products": [
        {
            "id": "iphone-16-pro-max",
            "name_ar": "ايفون 16 برو ماكس",
            "name_en": "iPhone 16 Pro Max",
            "category": "products",
            "stores": {
                "noon": {"url": "https://www.noon.com/saudi-ar/search?q=iphone+16+pro+max", "sku": ""},
                "amazon": {"url": "https://www.amazon.sa/s?k=iphone+16+pro+max", "asin": ""},
                "jarir": {"url": "https://www.jarir.com/sa-en/catalogsearch/result/?q=iphone+16+pro+max"},
                "extra": {"url": "https://www.extra.com/ar-sa/search/?q=iphone+16+pro+max"},
            }
        },
        {
            "id": "samsung-s25-ultra",
            "name_ar": "سامسونج S25 الترا",
            "name_en": "Samsung Galaxy S25 Ultra",
            "category": "products",
            "stores": {
                "noon": {"url": "https://www.noon.com/saudi-ar/search?q=samsung+s25+ultra"},
                "amazon": {"url": "https://www.amazon.sa/s?k=samsung+s25+ultra"},
                "jarir": {"url": "https://www.jarir.com/sa-en/catalogsearch/result/?q=samsung+s25+ultra"},
                "extra": {"url": "https://www.extra.com/ar-sa/search/?q=samsung+s25+ultra"},
            }
        },
        {
            "id": "ps5",
            "name_ar": "بلايستيشن 5",
            "name_en": "PlayStation 5",
            "category": "products",
            "stores": {
                "noon": {"url": "https://www.noon.com/saudi-ar/search?q=playstation+5"},
                "amazon": {"url": "https://www.amazon.sa/s?k=playstation+5"},
                "jarir": {"url": "https://www.jarir.com/sa-en/catalogsearch/result/?q=playstation+5"},
                "extra": {"url": "https://www.extra.com/ar-sa/search/?q=playstation+5"},
            }
        },
        {
            "id": "airpods-pro",
            "name_ar": "ايربودز برو",
            "name_en": "AirPods Pro",
            "category": "products",
            "stores": {
                "noon": {"url": "https://www.noon.com/saudi-ar/search?q=airpods+pro+2"},
                "amazon": {"url": "https://www.amazon.sa/s?k=airpods+pro+2"},
                "jarir": {"url": "https://www.jarir.com/sa-en/catalogsearch/result/?q=airpods+pro"},
                "extra": {"url": "https://www.extra.com/ar-sa/search/?q=airpods+pro"},
            }
        },
    ],
    # ========== GROCERY ==========
    "grocery": [
        {
            "id": "eggs-30",
            "name_ar": "بيض 30 حبة",
            "name_en": "Eggs 30 pack",
            "category": "grocery",
            "stores": {
                "carrefour": {"url": "https://www.carrefourksa.com/mafksa/en/search?keyword=eggs+30"},
                "danube": {"url": "https://www.danube.sa/en/search?q=eggs+30"},
                "tamimi": {"url": "https://shop.tamimimarkets.com/search?q=eggs"},
                "panda": {"url": "https://www.bindawood.com/search?q=eggs+30"},
                "nana": {"search": "eggs 30"},
            }
        },
        {
            "id": "milk-almarai-2l",
            "name_ar": "حليب المراعي 2 لتر",
            "name_en": "Almarai Milk 2L",
            "category": "grocery",
            "stores": {
                "carrefour": {"url": "https://www.carrefourksa.com/mafksa/en/search?keyword=almarai+milk+2l"},
                "danube": {"url": "https://www.danube.sa/en/search?q=almarai+milk"},
                "tamimi": {"url": "https://shop.tamimimarkets.com/search?q=almarai+milk"},
                "panda": {"url": "https://www.bindawood.com/search?q=almarai+milk+2l"},
            }
        },
        {
            "id": "rice-abu-kass-5kg",
            "name_ar": "رز أبو كاس 5 كيلو",
            "name_en": "Abu Kass Rice 5KG",
            "category": "grocery",
            "stores": {
                "carrefour": {"url": "https://www.carrefourksa.com/mafksa/en/search?keyword=abu+kass+rice+5kg"},
                "danube": {"url": "https://www.danube.sa/en/search?q=abu+kass+rice"},
                "tamimi": {"url": "https://shop.tamimimarkets.com/search?q=abu+kass+rice"},
                "panda": {"url": "https://www.bindawood.com/search?q=abu+kass+rice"},
            }
        },
        {
            "id": "water-arwa-12pack",
            "name_ar": "ماء اروى 12 حبة",
            "name_en": "Arwa Water 12 Pack",
            "category": "grocery",
            "stores": {
                "carrefour": {"url": "https://www.carrefourksa.com/mafksa/en/search?keyword=arwa+water"},
                "danube": {"url": "https://www.danube.sa/en/search?q=arwa+water"},
                "tamimi": {"url": "https://shop.tamimimarkets.com/search?q=arwa+water"},
                "panda": {"url": "https://www.bindawood.com/search?q=arwa+water"},
            }
        },
    ],
}


# ============================================================
# SCRAPER FUNCTIONS
# ============================================================

def extract_price_from_text(text):
    """Extract SAR price from text. Returns float or None."""
    if not text:
        return None
    # Remove thousands separators and normalize
    text = text.replace(",", "").replace("٬", "")
    # Match patterns like: SAR 2999, 2999 ر.س, ٢٩٩٩, 2,999.00
    patterns = [
        r'(\d+\.?\d*)\s*(?:ر\.س|ريال|SAR|SR)',
        r'(?:ر\.س|ريال|SAR|SR)\s*(\d+\.?\d*)',
        r'(\d{3,6}(?:\.\d{1,2})?)',  # bare number 3-6 digits
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            try:
                price = float(match.group(1))
                if 1 < price < 100000:  # sanity check
                    return price
            except (ValueError, IndexError):
                continue
    return None


def scrape_noon(product):
    """Scrape noon.com/saudi-ar for product price."""
    store_info = product["stores"].get("noon", {})
    url = store_info.get("url")
    if not url:
        return None

    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            print(f"  [noon] HTTP {resp.status_code} for {product['name_en']}")
            return None

        soup = BeautifulSoup(resp.text, "lxml")

        # Noon uses data attributes and specific classes for prices
        # Try multiple selectors
        price_selectors = [
            'span[data-qa="product-price"]',
            '.priceNow',
            '.price',
            '[class*="price"]',
        ]

        for selector in price_selectors:
            elements = soup.select(selector)
            for el in elements:
                price = extract_price_from_text(el.get_text())
                if price:
                    print(f"  [noon] {product['name_en']}: {price} SAR")
                    return price

        # Fallback: search all text for price patterns
        text = soup.get_text()
        prices = re.findall(r'(\d{2,6}(?:\.\d{1,2})?)\s*(?:ر\.س|SAR)', text)
        if prices:
            price = min(float(p) for p in prices if 100 < float(p) < 50000)
            print(f"  [noon] {product['name_en']}: {price} SAR (from text)")
            return price

    except Exception as e:
        print(f"  [noon] Error for {product['name_en']}: {e}")

    return None


def scrape_amazon_sa(product):
    """Scrape amazon.sa for product price."""
    store_info = product["stores"].get("amazon", {})
    url = store_info.get("url")
    if not url:
        return None

    try:
        headers = {**HEADERS, "Accept-Encoding": "gzip, deflate"}
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code != 200:
            print(f"  [amazon] HTTP {resp.status_code} for {product['name_en']}")
            return None

        soup = BeautifulSoup(resp.text, "lxml")

        # Amazon price selectors
        price_selectors = [
            '.a-price-whole',
            '#priceblock_ourprice',
            '#priceblock_dealprice',
            '.a-price .a-offscreen',
            '[data-a-color="price"] .a-offscreen',
        ]

        for selector in price_selectors:
            elements = soup.select(selector)
            for el in elements:
                price = extract_price_from_text(el.get_text())
                if price:
                    print(f"  [amazon] {product['name_en']}: {price} SAR")
                    return price

    except Exception as e:
        print(f"  [amazon] Error for {product['name_en']}: {e}")

    return None


def scrape_carrefour_ksa(product):
    """Scrape carrefourksa.com for product price."""
    store_info = product["stores"].get("carrefour", {})
    url = store_info.get("url")
    if not url:
        return None

    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            print(f"  [carrefour] HTTP {resp.status_code}")
            return None

        soup = BeautifulSoup(resp.text, "lxml")

        # Carrefour price selectors
        price_selectors = [
            '.product__price',
            '.css-1i90gmp',  # common Carrefour price class
            '[data-testid="product_price"]',
            '.price',
        ]

        for selector in price_selectors:
            elements = soup.select(selector)
            for el in elements:
                price = extract_price_from_text(el.get_text())
                if price:
                    print(f"  [carrefour] {product['name_en']}: {price} SAR")
                    return price

    except Exception as e:
        print(f"  [carrefour] Error for {product['name_en']}: {e}")

    return None


def scrape_danube(product):
    """Scrape danube.sa for product price."""
    store_info = product["stores"].get("danube", {})
    url = store_info.get("url")
    if not url:
        return None

    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            print(f"  [danube] HTTP {resp.status_code}")
            return None

        soup = BeautifulSoup(resp.text, "lxml")

        price_selectors = [
            '.product-price',
            '.price',
            '[class*="price"]',
        ]

        for selector in price_selectors:
            elements = soup.select(selector)
            for el in elements:
                price = extract_price_from_text(el.get_text())
                if price:
                    print(f"  [danube] {product['name_en']}: {price} SAR")
                    return price

    except Exception as e:
        print(f"  [danube] Error for {product['name_en']}: {e}")

    return None


def scrape_hungerstation(restaurant_slug, city="riyadh", district="al-ulaya"):
    """
    Scrape HungerStation web for restaurant menu prices.
    URL pattern: hungerstation.com/sa-en/restaurants/regions/{city}/{district}/{slug}
    """
    url = f"https://hungerstation.com/sa-en/restaurants/regions/{city}/{district}/{restaurant_slug}"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            print(f"  [hungerstation] HTTP {resp.status_code} for {restaurant_slug}")
            return {}

        soup = BeautifulSoup(resp.text, "lxml")
        menu_items = {}

        # Extract menu items and prices
        items = soup.select('.menu-item, [class*="menuItem"], [class*="product"]')
        for item in items:
            name_el = item.select_one('.item-name, .title, h3, h4')
            price_el = item.select_one('.price, [class*="price"]')

            if name_el and price_el:
                name = name_el.get_text(strip=True)
                price = extract_price_from_text(price_el.get_text())
                if price:
                    menu_items[name] = price

        return menu_items

    except Exception as e:
        print(f"  [hungerstation] Error: {e}")
        return {}


# ============================================================
# MAIN SCRAPING ORCHESTRATOR
# ============================================================

SCRAPERS = {
    "noon": scrape_noon,
    "amazon": scrape_amazon_sa,
    "carrefour": scrape_carrefour_ksa,
    "danube": scrape_danube,
}


def run_all_scrapers():
    """Run all scrapers and update prices.json."""
    print(f"\n{'='*60}")
    print(f"وفّر - Price Scraper")
    print(f"Started: {datetime.now(timezone.utc).isoformat()}")
    print(f"{'='*60}\n")

    # Load existing prices
    if PRICES_FILE.exists():
        with open(PRICES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {"last_updated": "", "sources": {}, "prices": {}}

    results = data.get("prices", {})
    updates_count = 0
    errors_count = 0

    # Scrape each category
    for category, products in PRODUCTS.items():
        print(f"\n--- Category: {category} ---")

        for product in products:
            product_id = product["id"]
            print(f"\nProduct: {product['name_en']}")

            if product_id not in results:
                results[product_id] = {
                    "name_ar": product["name_ar"],
                    "name_en": product["name_en"],
                    "category": product["category"],
                    "prices": {},
                    "last_checked": "",
                }

            for store_name, store_info in product["stores"].items():
                scraper = SCRAPERS.get(store_name)
                if not scraper:
                    continue

                try:
                    price = scraper(product)
                    if price:
                        old_price = results[product_id]["prices"].get(store_name, {}).get("price")
                        results[product_id]["prices"][store_name] = {
                            "price": price,
                            "updated": datetime.now(timezone.utc).isoformat(),
                            "changed": old_price != price if old_price else True,
                        }
                        updates_count += 1

                        if old_price and old_price != price:
                            diff = price - old_price
                            arrow = "↑" if diff > 0 else "↓"
                            print(f"  ** PRICE CHANGE: {store_name} {old_price} → {price} ({arrow}{abs(diff):.0f})")
                    else:
                        errors_count += 1

                except Exception as e:
                    print(f"  Error scraping {store_name}: {e}")
                    errors_count += 1

            results[product_id]["last_checked"] = datetime.now(timezone.utc).isoformat()

    # Save results
    data["prices"] = results
    data["last_updated"] = datetime.now(timezone.utc).isoformat()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(PRICES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"\n{'='*60}")
    print(f"Done! Updates: {updates_count}, Errors: {errors_count}")
    print(f"Saved to: {PRICES_FILE}")
    print(f"{'='*60}\n")

    return updates_count, errors_count


if __name__ == "__main__":
    run_all_scrapers()
