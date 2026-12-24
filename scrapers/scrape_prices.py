#!/usr/bin/env python3
"""
وفّر - نظام سحب الأسعار الشامل
Waffir - Comprehensive Price Scraping System

Scrapes real prices from ALL Saudi e-commerce, grocery, and delivery apps.
Runs via GitHub Actions every 4 hours.

Supported stores:
  E-commerce: noon, amazon, jarir, extra
  Grocery: carrefour, danube, tamimi, panda, nana
  Shopping: noon, amazon, aliexpress, shein, temu
  Food delivery: hungerstation (web scrape)
"""

import json
import re
import sys
import os
import time
import random
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus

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
INDEX_HTML = Path(__file__).parent.parent / "index.html"

MAX_RETRIES = 2
REQUEST_TIMEOUT = 20
DELAY_BETWEEN = (1.5, 3.5)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "ar-SA,ar;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

HEADERS_MOBILE = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                  "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
                  "Mobile/15E148 Safari/604.1",
    "Accept-Language": "ar-SA,ar;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

CATEGORY_STORES = {
    "products": ["noon", "amazon", "jarir", "extra"],
    "shopping": ["noon", "amazon", "aliexpress", "shein", "temu"],
    "grocery": ["carrefour", "danube", "tamimi", "panda", "nana"],
    "restaurants": ["hungerstation", "jahez"],
}

DELIVERY_INFO = {
    "noon": {"delivery": 0, "detail": "توصيل مجاني — إكسبرس"},
    "amazon": {"delivery": 0, "detail": "توصيل مجاني — برايم"},
    "jarir": {"delivery": 0, "detail": "توصيل مجاني"},
    "extra": {"delivery": 0, "detail": "توصيل مجاني"},
    "carrefour": {"delivery": 15, "detail": "توصيل ~15 ر.س"},
    "danube": {"delivery": 15, "detail": "توصيل ~15 ر.س"},
    "tamimi": {"delivery": 15, "detail": "توصيل ~15 ر.س"},
    "panda": {"delivery": 15, "detail": "توصيل ~15 ر.س"},
    "nana": {"delivery": 12, "detail": "توصيل ~12 ر.س"},
    "aliexpress": {"delivery": 0, "detail": "شحن مجاني — 15-30 يوم"},
    "shein": {"delivery": 0, "detail": "شحن مجاني — 7-15 يوم"},
    "temu": {"delivery": 0, "detail": "شحن مجاني — 7-15 يوم"},
    "hungerstation": {"delivery": 15, "detail": "توصيل ~15 ر.س"},
    "jahez": {"delivery": 15, "detail": "توصيل ~15 ر.س"},
    "keeta": {"delivery": 12, "detail": "توصيل ~12 ر.س"},
    "mrsool": {"delivery": 0, "detail": "توصيل حسب المسافة"},
    "ninja": {"delivery": 10, "detail": "توصيل ~10 ر.س"},
    "noon_min": {"delivery": 5, "detail": "توصيل ~5 ر.س — 15 دقيقة"},
}


def extract_price(text):
    if not text:
        return None
    text = str(text).replace(",", "").replace("\u066c", "").replace("\u00a0", " ")
    for ar, en in zip("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789"):
        text = text.replace(ar, en)
    patterns = [
        r'(\d+\.?\d*)\s*(?:ر\.?\s*س|ريال|SAR|SR)',
        r'(?:ر\.?\s*س|ريال|SAR|SR)\s*(\d+\.?\d*)',
        r'(\d{2,6}(?:\.\d{1,2})?)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            try:
                price = float(match.group(1))
                if 0.5 < price < 100000:
                    return round(price, 2)
            except (ValueError, IndexError):
                continue
    return None


def safe_request(url, headers=None, timeout=REQUEST_TIMEOUT):
    if headers is None:
        headers = HEADERS
    for attempt in range(MAX_RETRIES + 1):
        try:
            time.sleep(random.uniform(*DELAY_BETWEEN))
            resp = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
            if resp.status_code == 200:
                return resp
            elif resp.status_code == 429:
                time.sleep(min(30, 5 * (attempt + 1)))
            elif resp.status_code in (403, 503):
                time.sleep(3)
            else:
                return None
        except requests.exceptions.Timeout:
            time.sleep(2)
        except requests.exceptions.RequestException:
            if attempt < MAX_RETRIES:
                time.sleep(2)
    return None


def extract_products_from_html():
    if not INDEX_HTML.exists():
        return get_fallback_products()
    html = INDEX_HTML.read_text(encoding="utf-8")
    data_start = html.find("const DATA = {")
    data_end = html.find("const SUGGESTIONS", data_start)
    if data_start == -1 or data_end == -1:
        return get_fallback_products()
    data_section = html[data_start:data_end]
    categories = {}
    cat_names = ["restaurants", "grocery", "products", "shopping"]
    skip_keys = {"emoji", "cat", "img", "restaurant", "app", "price", "delivery", "detail"}
    for idx, cat in enumerate(cat_names):
        cat_start = data_section.find(f"{cat}: {{")
        if cat_start == -1:
            categories[cat] = []
            continue
        next_cats = cat_names[idx+1:]
        cat_end = len(data_section)
        for nc in next_cats:
            pos = data_section.find(f"{nc}: {{", cat_start + len(cat) + 5)
            if pos != -1 and pos < cat_end:
                cat_end = pos
                break
        cat_section = data_section[cat_start:cat_end]
        items = []
        for m in re.finditer(r"'([^']+)':\s*\{", cat_section):
            name = m.group(1)
            if name not in skip_keys and len(name) > 2:
                items.append(name)
        categories[cat] = items
        print(f"  {cat}: {len(items)} items")
    return categories


def get_fallback_products():
    return {
        "products": ["ايفون 18 برو ماكس", "سامسونج S25 الترا", "بلايستيشن 5",
                      "ايربودز برو", "ماك بوك اير", "آيباد برو"],
        "grocery": ["حليب المراعي", "بيض 30 حبة", "رز ابو كاس", "زيت عافية",
                     "دجاج فقيه", "ماء نوفا"],
        "shopping": ["كفر ايفون", "سماعات بلوتوث", "كيبل شحن"],
        "restaurants": ["بروستد البيك", "بيج ماك", "وابر"],
    }


# ============================================================
# STORE SCRAPERS
# ============================================================

def scrape_noon(name, cat="products"):
    q = quote_plus(name)
    api_url = f"https://www.noon.com/_svc/catalog/api/v3/u/search?q={q}&locale=ar-sa&sort%5Bby%5D=relevance&page=1&limit=1"
    headers = {**HEADERS, "X-Locale": "ar-sa", "Referer": f"https://www.noon.com/saudi-ar/search?q={q}"}
    resp = safe_request(api_url, headers=headers)
    if resp:
        try:
            hits = resp.json().get("hits", [])
            if hits:
                price = hits[0].get("sale_price") or hits[0].get("price") or hits[0].get("offer_price")
                if price:
                    p = extract_price(str(price))
                    if p:
                        print(f"    [noon] {name}: {p}")
                        return p
        except (json.JSONDecodeError, KeyError, TypeError):
            pass
    url = f"https://www.noon.com/saudi-ar/search?q={q}"
    resp = safe_request(url)
    if resp:
        soup = BeautifulSoup(resp.text, "lxml")
        for sel in ['[data-qa="product-price"]', '.priceNow', '.price']:
            for el in soup.select(sel):
                p = extract_price(el.get_text())
                if p:
                    print(f"    [noon] {name}: {p}")
                    return p
    return None


def scrape_amazon(name, cat="products"):
    q = quote_plus(name)
    url = f"https://www.amazon.sa/s?k={q}&language=ar_AE"
    resp = safe_request(url, headers={**HEADERS, "Accept-Encoding": "gzip, deflate"})
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, "lxml")
    for sel in ['.a-price-whole', '.a-price .a-offscreen', '.a-color-price']:
        for el in soup.select(sel):
            p = extract_price(el.get_text())
            if p:
                print(f"    [amazon] {name}: {p}")
                return p
    return None


def scrape_jarir(name, cat="products"):
    q = quote_plus(name)
    url = f"https://www.jarir.com/sa-en/catalogsearch/result/?q={q}"
    resp = safe_request(url)
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, "lxml")
    for sel in ['.product-price .price', '.special-price .price', '.regular-price .price',
                '[data-price-amount]', '.price-box .price']:
        for el in soup.select(sel):
            amount = el.get("data-price-amount")
            if amount:
                try:
                    p = float(amount)
                    if 1 < p < 100000:
                        print(f"    [jarir] {name}: {p}")
                        return round(p, 2)
                except ValueError:
                    pass
            p = extract_price(el.get_text())
            if p:
                print(f"    [jarir] {name}: {p}")
                return p
    return None


def scrape_extra(name, cat="products"):
    q = quote_plus(name)
    url = f"https://www.extra.com/ar-sa/search/?q={q}"
    resp = safe_request(url)
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, "lxml")
    for sel in ['.product-price', '.price', '[class*="ProductPrice"]', '.plp-product__price']:
        for el in soup.select(sel):
            p = extract_price(el.get_text())
            if p:
                print(f"    [extra] {name}: {p}")
                return p
    return None


def scrape_carrefour(name, cat="grocery"):
    q = quote_plus(name)
    api_url = f"https://www.carrefourksa.com/api/v1/search?keyword={q}&lang=ar&pageSize=1"
    resp = safe_request(api_url, headers={**HEADERS_MOBILE, "Accept": "application/json"})
    if resp:
        try:
            data = resp.json()
            products = data.get("data", {}).get("products", []) or data.get("products", [])
            if products:
                pr = products[0].get("price", {})
                price = pr.get("price") or pr.get("formattedValue")
                if price:
                    p = extract_price(str(price))
                    if p:
                        print(f"    [carrefour] {name}: {p}")
                        return p
        except (json.JSONDecodeError, KeyError):
            pass
    url = f"https://www.carrefourksa.com/mafksa/ar/search?keyword={q}"
    resp = safe_request(url)
    if resp:
        soup = BeautifulSoup(resp.text, "lxml")
        for sel in ['.product__price', '.price', '[data-testid="product_price"]']:
            for el in soup.select(sel):
                p = extract_price(el.get_text())
                if p:
                    print(f"    [carrefour] {name}: {p}")
                    return p
    return None


def scrape_danube(name, cat="grocery"):
    q = quote_plus(name)
    url = f"https://www.danube.sa/ar/search?q={q}"
    resp = safe_request(url)
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, "lxml")
    for sel in ['.product-price', '.price', '[class*="price"]']:
        for el in soup.select(sel):
            p = extract_price(el.get_text())
            if p:
                print(f"    [danube] {name}: {p}")
                return p
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            ld = json.loads(script.string)
            if isinstance(ld, dict) and "offers" in ld:
                price = ld["offers"].get("price") or ld["offers"].get("lowPrice")
                if price:
                    p = extract_price(str(price))
                    if p:
                        print(f"    [danube] {name}: {p}")
                        return p
        except (json.JSONDecodeError, KeyError, TypeError):
            continue
    return None


def scrape_tamimi(name, cat="grocery"):
    q = quote_plus(name)
    url = f"https://shop.tamimimarkets.com/search?q={q}"
    resp = safe_request(url)
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, "lxml")
    for sel in ['.product-price', '.price', '[class*="price"]']:
        for el in soup.select(sel):
            p = extract_price(el.get_text())
            if p:
                print(f"    [tamimi] {name}: {p}")
                return p
    return None


def scrape_panda(name, cat="grocery"):
    q = quote_plus(name)
    url = f"https://www.bindawood.com/search?q={q}"
    resp = safe_request(url)
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, "lxml")
    for sel in ['.product-price', '.price', '[class*="price"]']:
        for el in soup.select(sel):
            p = extract_price(el.get_text())
            if p:
                print(f"    [panda] {name}: {p}")
                return p
    return None


def scrape_nana(name, cat="grocery"):
    q = quote_plus(name)
    url = f"https://www.nana.sa/search?q={q}"
    resp = safe_request(url, headers=HEADERS_MOBILE)
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, "lxml")
    for sel in ['.product-price', '.price', '[class*="price"]', '[class*="Price"]']:
        for el in soup.select(sel):
            p = extract_price(el.get_text())
            if p:
                print(f"    [nana] {name}: {p}")
                return p
    return None


def scrape_aliexpress(name, cat="shopping"):
    q = quote_plus(name)
    url = f"https://www.aliexpress.com/w/wholesale-{q.replace('+', '-')}.html?SearchText={q}"
    resp = safe_request(url)
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, "lxml")
    for sel in ['.search-card-e--price', '[class*="price"]']:
        for el in soup.select(sel):
            p = extract_price(el.get_text())
            if p:
                print(f"    [aliexpress] {name}: {p}")
                return p
    return None


def scrape_shein(name, cat="shopping"):
    q = quote_plus(name)
    url = f"https://ar.shein.com/pdsearch/{q}/"
    resp = safe_request(url)
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, "lxml")
    for sel in ['.product-card__price', '.normal-price-ctn__sale-price', '[class*="price"]']:
        for el in soup.select(sel):
            p = extract_price(el.get_text())
            if p:
                print(f"    [shein] {name}: {p}")
                return p
    return None


def scrape_temu(name, cat="shopping"):
    q = quote_plus(name)
    url = f"https://www.temu.com/search_result.html?search_key={q}"
    resp = safe_request(url)
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, "lxml")
    for sel in ['[class*="price"]']:
        for el in soup.select(sel):
            p = extract_price(el.get_text())
            if p:
                print(f"    [temu] {name}: {p}")
                return p
    return None


def scrape_hungerstation(name, cat="restaurants"):
    q = quote_plus(name)
    url = f"https://hungerstation.com/sa-ar/search?q={q}"
    resp = safe_request(url, headers=HEADERS_MOBILE)
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, "lxml")
    for sel in ['.menu-item__price', '.price', '[class*="price"]']:
        for el in soup.select(sel):
            p = extract_price(el.get_text())
            if p:
                print(f"    [hungerstation] {name}: {p}")
                return p
    return None


SCRAPERS = {
    "noon": scrape_noon, "amazon": scrape_amazon, "jarir": scrape_jarir,
    "extra": scrape_extra, "carrefour": scrape_carrefour, "danube": scrape_danube,
    "tamimi": scrape_tamimi, "panda": scrape_panda, "nana": scrape_nana,
    "aliexpress": scrape_aliexpress, "shein": scrape_shein, "temu": scrape_temu,
    "hungerstation": scrape_hungerstation,
}


def run_all_scrapers():
    start = datetime.now(timezone.utc)
    print(f"\n{'='*60}")
    print(f"وفّر — Comprehensive Price Scraper")
    print(f"Started: {start.isoformat()}")
    print(f"{'='*60}\n")

    print("Extracting products from index.html...")
    all_products = extract_products_from_html()
    total = sum(len(v) for v in all_products.values())
    print(f"Total: {total}\n")

    if PRICES_FILE.exists():
        with open(PRICES_FILE, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                data = {}
    else:
        data = {}

    prices = data.get("prices", {})
    updates = errors = skipped = 0

    for category, names in all_products.items():
        stores = CATEGORY_STORES.get(category, [])
        print(f"\n--- {category} ({len(names)} items × {len(stores)} stores) ---")
        if category not in prices:
            prices[category] = {}

        for i, name in enumerate(names, 1):
            print(f"\n  [{i}/{len(names)}] {name}")
            scraped = []
            for store in stores:
                scraper = SCRAPERS.get(store)
                if not scraper:
                    continue
                try:
                    price = scraper(name, category)
                    if price:
                        info = DELIVERY_INFO.get(store, {"delivery": 0, "detail": ""})
                        scraped.append({
                            "app": store,
                            "price": price,
                            "delivery": info["delivery"],
                            "detail": f"{info['detail']} — سعر محدّث",
                        })
                        updates += 1
                    else:
                        errors += 1
                except Exception as e:
                    print(f"    ERROR [{store}]: {e}")
                    errors += 1

            if scraped:
                existing = prices[category].get(name, {}).get("prices", [])
                scraped_apps = {p["app"] for p in scraped}
                for ep in existing:
                    if ep["app"] not in scraped_apps:
                        scraped.append(ep)
                prices[category][name] = {
                    "prices": sorted(scraped, key=lambda x: x["price"])
                }
            else:
                skipped += 1

    end = datetime.now(timezone.utc)
    data["prices"] = prices
    data["metadata"] = {
        "last_updated": end.isoformat(),
        "update_frequency": "كل 4 ساعات",
        "currency": "SAR",
        "total_products": total,
        "updates": updates,
        "errors": errors,
        "skipped": skipped,
        "duration_seconds": round((end - start).total_seconds()),
        "stores": list(SCRAPERS.keys()),
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(PRICES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"\n{'='*60}")
    print(f"DONE in {(end-start).total_seconds():.0f}s — Updates: {updates}, Errors: {errors}, Skipped: {skipped}")
    print(f"{'='*60}\n")
    return updates, errors


if __name__ == "__main__":
    run_all_scrapers()
