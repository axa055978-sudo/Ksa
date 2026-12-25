#!/usr/bin/env python3
"""
وفّر - نظام سحب الأسعار v2
Waffir - Price Scraper v2

Fast, focused scraping from stores that actually work.
Runs via GitHub Actions every 4 hours.
Target: finish in <30 minutes.

Working stores: noon (API), amazon (HTML), jarir (HTML), extra (HTML)
Grocery: carrefour (API), danube (HTML)
Skip: tamimi/panda/nana (SPA/blocked), aliexpress/shein/temu (heavy anti-bot)
"""

import json
import re
import sys
import time
import random
import concurrent.futures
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

TIMEOUT = 15
DELAY = (0.5, 1.2)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEADERS = {
    "User-Agent": UA,
    "Accept-Language": "ar-SA,ar;q=0.9,en;q=0.7",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# Which stores to try per category — only ones that actually return data
CATEGORY_STORES = {
    "products": ["noon", "amazon", "jarir", "extra"],
    "shopping": ["noon", "amazon"],
    "grocery": ["carrefour", "danube"],
    "restaurants": [],  # food delivery apps don't have scrapeable web search
}

DELIVERY = {
    "noon": (0, "توصيل مجاني — إكسبرس"),
    "amazon": (0, "توصيل مجاني — برايم"),
    "jarir": (0, "توصيل مجاني"),
    "extra": (0, "توصيل مجاني"),
    "carrefour": (15, "توصيل ~15 ر.س"),
    "danube": (15, "توصيل ~15 ر.س"),
}


def extract_price(text):
    if not text:
        return None
    text = str(text).replace(",", "").replace("\u066c", "").replace("\u00a0", " ").strip()
    for ar, en in zip("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789"):
        text = text.replace(ar, en)
    for pat in [
        r'(\d+\.?\d*)\s*(?:ر\.?\s*س|ريال|SAR|SR)',
        r'(?:ر\.?\s*س|ريال|SAR|SR)\s*(\d+\.?\d*)',
    ]:
        m = re.search(pat, text)
        if m:
            try:
                p = float(m.group(1))
                if 0.5 < p < 50000:
                    return round(p, 2)
            except (ValueError, IndexError):
                pass
    # Bare number only if 2-5 digits (avoid matching random numbers)
    m = re.search(r'(\d{2,5}(?:\.\d{1,2})?)', text)
    if m:
        p = float(m.group(1))
        if 1 < p < 50000:
            return round(p, 2)
    return None


def get(url, headers=None, retries=1):
    h = headers or HEADERS
    for i in range(retries + 1):
        try:
            time.sleep(random.uniform(*DELAY))
            r = requests.get(url, headers=h, timeout=TIMEOUT, allow_redirects=True)
            if r.status_code == 200:
                return r
            if r.status_code == 429:
                time.sleep(5)
            elif r.status_code in (403, 503) and i < retries:
                time.sleep(2)
            else:
                return None
        except Exception:
            if i < retries:
                time.sleep(1)
    return None


# ============================================================
# SCRAPERS — only stores proven to work
# ============================================================

def scrape_noon(name):
    q = quote_plus(name)
    # Noon catalog API — fast, returns JSON
    url = f"https://www.noon.com/_svc/catalog/api/v3/u/search?q={q}&locale=ar-sa&sort%5Bby%5D=relevance&page=1&limit=1"
    h = {**HEADERS, "X-Locale": "ar-sa", "Referer": f"https://www.noon.com/saudi-ar/search?q={q}"}
    r = get(url, headers=h)
    if r:
        try:
            hits = r.json().get("hits", [])
            if hits:
                hit = hits[0]
                for key in ("sale_price", "price", "offer_price"):
                    val = hit.get(key)
                    if val:
                        p = extract_price(str(val))
                        if p:
                            return p
        except (json.JSONDecodeError, KeyError, TypeError):
            pass
    # Fallback: HTML
    r = get(f"https://www.noon.com/saudi-ar/search?q={q}")
    if r:
        soup = BeautifulSoup(r.text, "lxml")
        for sel in ['[data-qa="product-price"]', '.priceNow', 'span.price']:
            for el in soup.select(sel)[:3]:
                p = extract_price(el.get_text())
                if p:
                    return p
    return None


def scrape_amazon(name):
    q = quote_plus(name)
    r = get(f"https://www.amazon.sa/s?k={q}&language=ar_AE")
    if not r:
        return None
    soup = BeautifulSoup(r.text, "lxml")
    # Amazon uses .a-price-whole for the integer part
    for el in soup.select('.a-price .a-offscreen')[:5]:
        p = extract_price(el.get_text())
        if p:
            return p
    for el in soup.select('.a-price-whole')[:5]:
        p = extract_price(el.get_text())
        if p:
            return p
    return None


def scrape_jarir(name):
    q = quote_plus(name)
    r = get(f"https://www.jarir.com/sa-en/catalogsearch/result/?q={q}")
    if not r:
        return None
    soup = BeautifulSoup(r.text, "lxml")
    # data-price-amount is the most reliable
    for el in soup.select('[data-price-amount]')[:5]:
        try:
            p = float(el['data-price-amount'])
            if 1 < p < 50000:
                return round(p, 2)
        except (ValueError, KeyError):
            pass
    for sel in ['.special-price .price', '.regular-price .price', '.price-box .price']:
        for el in soup.select(sel)[:3]:
            p = extract_price(el.get_text())
            if p:
                return p
    return None


def scrape_extra(name):
    q = quote_plus(name)
    r = get(f"https://www.extra.com/ar-sa/search/?q={q}")
    if not r:
        return None
    soup = BeautifulSoup(r.text, "lxml")
    for sel in ['.product-price', '[class*="ProductPrice"]', '.plp-product__price', '.price']:
        for el in soup.select(sel)[:3]:
            p = extract_price(el.get_text())
            if p:
                return p
    # Try JSON-LD
    for script in soup.select('script[type="application/ld+json"]')[:3]:
        try:
            ld = json.loads(script.string or "")
            if isinstance(ld, list):
                ld = ld[0] if ld else {}
            offers = ld.get("offers", ld.get("Offers", {}))
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            for key in ("price", "lowPrice"):
                val = offers.get(key)
                if val:
                    p = extract_price(str(val))
                    if p:
                        return p
        except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
            continue
    return None


def scrape_carrefour(name):
    q = quote_plus(name)
    # Carrefour has a search API
    api = f"https://www.carrefourksa.com/api/v7/search?keyword={q}&lang=ar&pageSize=1&currentPage=0"
    h = {**HEADERS, "Accept": "application/json", "serviceName": "mafksa"}
    r = get(api, headers=h)
    if r:
        try:
            data = r.json()
            prods = (data.get("data", {}).get("products", []) or
                     data.get("products", []) or [])
            if prods:
                pr = prods[0]
                for key in ("price", "originalPrice"):
                    val = pr.get(key)
                    if isinstance(val, dict):
                        val = val.get("price") or val.get("value")
                    if val:
                        p = extract_price(str(val))
                        if p:
                            return p
        except (json.JSONDecodeError, KeyError, TypeError):
            pass
    # Fallback HTML
    r = get(f"https://www.carrefourksa.com/mafksa/ar/search?keyword={q}")
    if r:
        soup = BeautifulSoup(r.text, "lxml")
        for sel in ['.product__price', '[data-testid*="price"]', '.price']:
            for el in soup.select(sel)[:3]:
                p = extract_price(el.get_text())
                if p:
                    return p
    return None


def scrape_danube(name):
    q = quote_plus(name)
    r = get(f"https://www.danube.sa/ar/search?q={q}")
    if not r:
        return None
    soup = BeautifulSoup(r.text, "lxml")
    for sel in ['.product-price', '[class*="price"]', '.price']:
        for el in soup.select(sel)[:5]:
            text = el.get_text().strip()
            # Skip if it looks like "delivery" or "minimum order"
            if any(w in text for w in ["توصيل", "حد أدنى", "delivery", "minimum"]):
                continue
            p = extract_price(text)
            if p:
                return p
    # JSON-LD
    for script in soup.select('script[type="application/ld+json"]')[:3]:
        try:
            ld = json.loads(script.string or "")
            if isinstance(ld, dict):
                offers = ld.get("offers", {})
                if isinstance(offers, list):
                    offers = offers[0] if offers else {}
                val = offers.get("price") or offers.get("lowPrice")
                if val:
                    p = extract_price(str(val))
                    if p:
                        return p
        except (json.JSONDecodeError, KeyError, TypeError):
            continue
    return None


SCRAPERS = {
    "noon": scrape_noon,
    "amazon": scrape_amazon,
    "jarir": scrape_jarir,
    "extra": scrape_extra,
    "carrefour": scrape_carrefour,
    "danube": scrape_danube,
}


# ============================================================
# PRODUCT EXTRACTION
# ============================================================

def extract_products():
    if not INDEX_HTML.exists():
        return {}
    html = INDEX_HTML.read_text(encoding="utf-8")
    ds = html.find("const DATA = {")
    de = html.find("const SUGGESTIONS", ds)
    if ds == -1 or de == -1:
        return {}
    data = html[ds:de]
    skip = {"emoji", "cat", "img", "restaurant", "app", "price", "delivery", "detail", "desc"}
    cats_order = ["restaurants", "grocery", "products", "shopping"]
    result = {}
    for idx, cat in enumerate(cats_order):
        cs = data.find(f"{cat}: {{")
        if cs == -1:
            result[cat] = []
            continue
        ce = len(data)
        for nc in cats_order[idx+1:]:
            pos = data.find(f"{nc}: {{", cs + len(cat) + 5)
            if pos != -1:
                ce = pos
                break
        section = data[cs:ce]
        items = []
        for m in re.finditer(r"'([^']+)':\s*\{", section):
            n = m.group(1)
            if n not in skip and len(n) > 2:
                items.append(n)
        result[cat] = items
        print(f"  {cat}: {len(items)} items")
    return result


def scrape_product(name, stores):
    """Scrape one product across its stores. Returns list of price entries."""
    results = []
    for store in stores:
        fn = SCRAPERS.get(store)
        if not fn:
            continue
        try:
            price = fn(name)
            if price:
                d, detail = DELIVERY.get(store, (0, ""))
                results.append({
                    "app": store,
                    "price": price,
                    "delivery": d,
                    "detail": f"{detail} — سعر محدّث",
                })
        except Exception as e:
            print(f"      ERR [{store}]: {e}")
    return results


def run():
    start = datetime.now(timezone.utc)
    print(f"\n{'='*50}")
    print(f"وفّر — Price Scraper v2")
    print(f"Started: {start.isoformat()}")
    print(f"{'='*50}\n")

    print("Extracting products...")
    products = extract_products()
    total = sum(len(v) for v in products.values())
    print(f"Total: {total}\n")

    # Load existing
    if PRICES_FILE.exists():
        try:
            data = json.loads(PRICES_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    else:
        data = {}

    prices = data.get("prices", {})
    updates = errors = skipped = 0

    for cat, names in products.items():
        stores = CATEGORY_STORES.get(cat, [])
        if not stores:
            print(f"\n--- {cat}: skipping (no scrapeable stores) ---")
            skipped += len(names)
            continue

        print(f"\n--- {cat} ({len(names)} items × {len(stores)} stores: {', '.join(stores)}) ---")
        if cat not in prices:
            prices[cat] = {}

        for i, name in enumerate(names, 1):
            print(f"  [{i}/{len(names)}] {name}", end="", flush=True)
            scraped = scrape_product(name, stores)

            if scraped:
                # Merge with existing prices from stores we didn't scrape
                existing = prices[cat].get(name, {}).get("prices", [])
                scraped_apps = {p["app"] for p in scraped}
                for ep in existing:
                    if ep["app"] not in scraped_apps:
                        scraped.append(ep)
                prices[cat][name] = {
                    "prices": sorted(scraped, key=lambda x: x["price"])
                }
                print(f" ✓ {len(scraped)} prices")
                updates += 1
            else:
                print(f" ✗")
                errors += 1

    end = datetime.now(timezone.utc)
    dur = (end - start).total_seconds()

    data["prices"] = prices
    data["metadata"] = {
        "last_updated": end.isoformat(),
        "update_frequency": "كل 4 ساعات",
        "currency": "SAR",
        "total_products": total,
        "updates": updates,
        "errors": errors,
        "skipped": skipped,
        "duration_seconds": round(dur),
        "stores": list(SCRAPERS.keys()),
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PRICES_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n{'='*50}")
    print(f"DONE in {dur:.0f}s — ✓{updates} ✗{errors} ⏭{skipped}")
    print(f"{'='*50}\n")
    return updates, errors


if __name__ == "__main__":
    run()
