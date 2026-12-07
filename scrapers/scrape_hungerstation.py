#!/usr/bin/env python3
"""
وفّر - سحب أسعار هنقرستيشن
Waffir - HungerStation Price Scraper

HungerStation has a PUBLIC web interface with browsable menus and prices!
URL pattern: hungerstation.com/sa-en/restaurants/regions/{city}/{district}/{slug}

This scraper:
1. Gets restaurant list by city/district
2. Opens each restaurant's menu page
3. Extracts item names and prices in SAR
4. Saves to prices.json
"""

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install",
                          "requests", "beautifulsoup4", "lxml", "--quiet"])
    import requests
    from bs4 import BeautifulSoup


DATA_DIR = Path(__file__).parent.parent / "data"
PRICES_FILE = DATA_DIR / "prices.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "ar-SA,ar;q=0.9,en;q=0.8",
}

# Popular restaurants to track across delivery apps
# These are the same restaurants available on Jahez, HungerStation, Keeta, Mrsool
TRACKED_RESTAURANTS = {
    "albaik": {
        "name_ar": "البيك",
        "name_en": "Al Baik",
        "hungerstation_slugs": {
            "riyadh": ["al-baik"],
        },
        "items_to_track": [
            {"name_ar": "وجبة دجاج بروستد", "name_en": "Broasted Chicken Meal", "keywords": ["broast", "بروستد"]},
            {"name_ar": "وجبة ناجتس", "name_en": "Nuggets Meal", "keywords": ["nugget", "ناجتس"]},
            {"name_ar": "وجبة شرمب", "name_en": "Shrimp Meal", "keywords": ["shrimp", "جمبري", "شرمب"]},
        ]
    },
    "mcdonalds": {
        "name_ar": "ماكدونالدز",
        "name_en": "McDonald's",
        "hungerstation_slugs": {
            "riyadh": ["mcdonalds"],
        },
        "items_to_track": [
            {"name_ar": "بيج ماك", "name_en": "Big Mac", "keywords": ["big mac", "بج ماك", "بيج ماك"]},
            {"name_ar": "ماك تشيكن", "name_en": "McChicken", "keywords": ["mcchicken", "ماك تشكن"]},
            {"name_ar": "تشيكن ماك ناجتس", "name_en": "Chicken McNuggets", "keywords": ["nugget", "ناجتس"]},
        ]
    },
    "kfc": {
        "name_ar": "كنتاكي",
        "name_en": "KFC",
        "hungerstation_slugs": {
            "riyadh": ["kfc"],
        },
        "items_to_track": [
            {"name_ar": "وجبة ميقا", "name_en": "Mega Meal", "keywords": ["mega", "ميقا"]},
            {"name_ar": "وجبة زنجر", "name_en": "Zinger Meal", "keywords": ["zinger", "زنجر"]},
        ]
    },
    "shawarmer": {
        "name_ar": "شاورمر",
        "name_en": "Shawarmer",
        "hungerstation_slugs": {
            "riyadh": ["shawarmer"],
        },
        "items_to_track": [
            {"name_ar": "شاورما عربي", "name_en": "Arabic Shawarma", "keywords": ["عربي", "arabic"]},
            {"name_ar": "شاورما فرنسي", "name_en": "French Shawarma", "keywords": ["فرنسي", "french"]},
        ]
    },
    "kudu": {
        "name_ar": "كودو",
        "name_en": "Kudu",
        "hungerstation_slugs": {
            "riyadh": ["kudu"],
        },
        "items_to_track": [
            {"name_ar": "ساندوتش دجاج", "name_en": "Chicken Sandwich", "keywords": ["chicken", "دجاج"]},
        ]
    },
}


def extract_price(text):
    """Extract SAR price from text."""
    if not text:
        return None
    text = text.replace(",", "").replace("٬", "")
    patterns = [
        r'(\d+\.?\d*)\s*(?:ر\.س|ريال|SAR|SR)',
        r'(?:ر\.س|ريال|SAR|SR)\s*(\d+\.?\d*)',
        r'(\d{1,4}(?:\.\d{1,2})?)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            try:
                price = float(match.group(1))
                if 1 < price < 5000:
                    return price
            except (ValueError, IndexError):
                continue
    return None


def get_restaurant_list(city="riyadh", district=None):
    """Get list of restaurants from HungerStation for a city/district."""
    if district:
        url = f"https://hungerstation.com/sa-en/restaurants/regions/{city}/{district}"
    else:
        url = f"https://hungerstation.com/sa-en/restaurants/regions/{city}"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            print(f"  HTTP {resp.status_code} getting restaurant list")
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        restaurants = []

        # Find restaurant links
        links = soup.select('a[href*="/restaurants/"]')
        for link in links:
            href = link.get("href", "")
            name = link.get_text(strip=True)
            if name and "/regions/" in href:
                restaurants.append({"name": name, "url": href})

        return restaurants

    except Exception as e:
        print(f"  Error getting restaurant list: {e}")
        return []


def scrape_restaurant_menu(restaurant_url):
    """Scrape a specific restaurant's menu from HungerStation."""
    try:
        if not restaurant_url.startswith("http"):
            restaurant_url = f"https://hungerstation.com{restaurant_url}"

        resp = requests.get(restaurant_url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            return {}

        soup = BeautifulSoup(resp.text, "lxml")
        menu = {}

        # Try various selectors for menu items
        selectors = [
            ('.menu-item', '.item-name', '.item-price'),
            ('[class*="menuItem"]', '[class*="name"]', '[class*="price"]'),
            ('.product-card', '.product-name', '.product-price'),
        ]

        for item_sel, name_sel, price_sel in selectors:
            items = soup.select(item_sel)
            if items:
                for item in items:
                    name_el = item.select_one(name_sel)
                    price_el = item.select_one(price_sel)
                    if name_el and price_el:
                        name = name_el.get_text(strip=True)
                        price = extract_price(price_el.get_text())
                        if price:
                            menu[name] = price
                break

        # Fallback: look for any price-like patterns in structured data
        if not menu:
            scripts = soup.select('script[type="application/ld+json"]')
            for script in scripts:
                try:
                    data = json.loads(script.string)
                    if isinstance(data, dict) and "hasMenu" in data:
                        for section in data.get("hasMenu", {}).get("hasMenuSection", []):
                            for item in section.get("hasMenuItem", []):
                                name = item.get("name", "")
                                offers = item.get("offers", {})
                                price = offers.get("price")
                                if name and price:
                                    menu[name] = float(price)
                except (json.JSONDecodeError, TypeError, ValueError):
                    continue

        return menu

    except Exception as e:
        print(f"  Error scraping menu: {e}")
        return {}


def run_hungerstation_scraper():
    """Main scraper for HungerStation."""
    print(f"\n{'='*60}")
    print(f"وفّر - HungerStation Scraper")
    print(f"Started: {datetime.now(timezone.utc).isoformat()}")
    print(f"{'='*60}\n")

    # Load existing data
    if PRICES_FILE.exists():
        with open(PRICES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {"last_updated": "", "sources": {}, "prices": {}}

    if "restaurant_prices" not in data:
        data["restaurant_prices"] = {}

    updates = 0

    for rest_id, rest_info in TRACKED_RESTAURANTS.items():
        print(f"\nRestaurant: {rest_info['name_en']} ({rest_info['name_ar']})")

        for city, slugs in rest_info.get("hungerstation_slugs", {}).items():
            for slug in slugs:
                print(f"  Checking HungerStation: {city}/{slug}")

                # Try to find the restaurant URL
                url = f"https://hungerstation.com/sa-en/restaurants/regions/{city}/al-ulaya/{slug}"
                menu = scrape_restaurant_menu(url)

                if menu:
                    print(f"  Found {len(menu)} menu items!")

                    key = f"hungerstation_{rest_id}"
                    if key not in data["restaurant_prices"]:
                        data["restaurant_prices"][key] = {
                            "restaurant": rest_info["name_ar"],
                            "app": "hungerstation",
                            "items": {},
                        }

                    for item_name, item_price in menu.items():
                        data["restaurant_prices"][key]["items"][item_name] = {
                            "price": item_price,
                            "updated": datetime.now(timezone.utc).isoformat(),
                        }
                        updates += 1
                else:
                    print(f"  No menu items found (may need headless browser)")

                time.sleep(2)  # Be polite

    # Save
    data["last_updated"] = datetime.now(timezone.utc).isoformat()
    with open(PRICES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"\nDone! {updates} price updates saved.")
    return updates


if __name__ == "__main__":
    run_hungerstation_scraper()
