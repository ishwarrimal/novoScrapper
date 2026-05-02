import os
import re
import json
import time
import uuid
import requests
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

AGENT_ID = "0ONAEDFCgkOj99lNmXKzVl0zrc43"
ORG_ID   = "uX3SJdFLjjaXmfss6DJt"
USER_ID  = "0ONAEDFCgkOj99lNmXKzVl0zrc43"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


def parse_price(price_str):
    """Convert human-readable price strings to an integer (INR).

    Examples:
        "2.1 Cr"          → 21000000
        "80 Lacks"        → 8000000
        "1.18 Cr Onwards" → 11800000
        "45000"           → 45000
        "50000+M"         → 50000
    """
    s = price_str.strip().lower()
    # Remove trailing noise: "onwards", "+"", "m", "per month"
    s = re.sub(r'\bonwards\b|\bper\s+month\b|\+m\b|\+', '', s).strip()

    multiplier = 1
    if re.search(r'\bcr(ore)?\b', s):
        multiplier = 10_000_000
        s = re.sub(r'\bcr(ore)?\b', '', s)
    elif re.search(r'\bl(ac|ak|akh)s?\b', s):
        multiplier = 100_000
        s = re.sub(r'\bl(ac|ak|akh)s?\b', '', s)

    s = s.strip()
    try:
        return int(float(s) * multiplier)
    except (ValueError, TypeError):
        return 0


def extract_area_size(custom_fields):
    """Return (size_int, unit_str) from the customFields list."""
    area_keywords = ("sqft", "sq.ft", "sq ft", "sft", "sq.feet", "square feet")
    for cf in custom_fields:
        val = cf.get("value", "").lower()
        if any(kw in val for kw in area_keywords):
            nums = re.findall(r'[\d,]+', val)
            if nums:
                return int(nums[0].replace(',', '')), "sqft"
    return 0, "sqft"


def transform_to_firestore(scraped):
    """Map the raw scraped dict to the Firestore property schema."""
    now = datetime.now(timezone.utc).isoformat()

    # --- price ---
    price_int = parse_price(scraped.get("price", "0"))

    # --- propertyFor ---
    label = scraped.get("label", "").lower()
    status = scraped.get("status", "").lower()
    property_for = "rent" if ("rent" in label or "rent" in status) else "sale"

    # --- propertyType ---
    property_type = scraped.get("propertyType", "apartment").lower()

    # --- areaSize from customFields ---
    area_size, area_unit = extract_area_size(scraped.get("customFields", []))

    # --- customFields: keep existing + append amenities as one entry ---
    custom_fields = list(scraped.get("customFields", []))
    amenities = scraped.get("amenities", [])
    if amenities:
        custom_fields.append({"key": "Amenities", "value": ", ".join(amenities)})

    # --- description: build a one-liner from key overview fields ---
    desc_parts = [cf["value"] for cf in custom_fields
                  if cf.get("key") in ("Configuration", "Unit Variant", "Total Land Area")]
    description = " | ".join(desc_parts) if desc_parts else ""

    return {
        "additionalNotes": None,
        "agentId": AGENT_ID,
        "areaSize": area_size,
        "areaUnit": area_unit,
        "createdAt": now,
        "customFields": custom_fields,
        "description": description,
        "locality": scraped.get("location") or None,
        "location": None,
        "mediaUrls": scraped.get("imageUrls", []),
        "orgId": ORG_ID,
        "ownerName": None,
        "ownerNumber": None,
        "price": price_int,
        "propertyFor": property_for,
        "propertyType": property_type,
        "shareToken": str(uuid.uuid4()),
        "title": scraped.get("title", ""),
        "updatedAt": now,
        "userId": USER_ID,
    }

def get_all_property_links(base_listing_url):
    """Crawl all paginated listing pages and return unique property detail URLs."""
    property_links = set()
    current_url = base_listing_url
    visited_pages = set()

    while current_url and current_url not in visited_pages:
        print(f"Fetching listing page: {current_url}")
        visited_pages.add(current_url)

        try:
            res = requests.get(current_url, headers=HEADERS, timeout=20)
            res.raise_for_status()
        except requests.RequestException as e:
            print(f"Failed to fetch {current_url}: {e}")
            break

        soup = BeautifulSoup(res.content, "html.parser")

        # Each property card is an <article class="property-item ...">
        # The title link and image link both point to the detail URL.
        for article in soup.select("article.property-item"):
            link = article.select_one("h2.property-title a, a.property-image")
            if link and link.get("href"):
                href = link["href"]
                if not href.startswith("http"):
                    href = "https://metroprop.in" + href
                if "/property/" in href:
                    property_links.add(href)

        # Pagination: look for <a class="next page-numbers">
        current_url = None
        next_link = soup.select_one("a.next.page-numbers")
        if next_link and next_link.get("href"):
            current_url = next_link["href"]

    print(f"Found {len(property_links)} unique property URLs across {len(visited_pages)} page(s).")
    return list(property_links)


def parse_overview_tables(soup):
    """Extract key/value rows from all overview tables in the description section."""
    custom_fields = []
    seen_keys = set()

    description_wrapper = soup.select_one(".description-inner-wrapper")
    if not description_wrapper:
        return custom_fields

    for row in description_wrapper.select("table tr"):
        cols = row.find_all("td")
        if len(cols) < 2:
            continue
        key = cols[0].get_text(separator=" ", strip=True)
        val = cols[1].get_text(separator=" ", strip=True)
        # Skip header rows (orange header class) and empty rows
        if not key or not val:
            continue
        # Deduplicate
        if key in seen_keys:
            continue
        seen_keys.add(key)
        custom_fields.append({"key": key, "value": val})

    return custom_fields


def get_property_details(url):
    """Scrape a single property detail page and return a structured dict."""
    print(f"  Scraping: {url}")

    try:
        res = requests.get(url, headers=HEADERS, timeout=20)
        res.raise_for_status()
    except requests.RequestException as e:
        print(f"  Failed: {e}")
        return None

    soup = BeautifulSoup(res.content, "html.parser")

    # Title
    title_el = soup.select_one("h1.property-title")
    title = title_el.get_text(strip=True) if title_el else ""

    # Price
    price_el = soup.select_one(".property-detail-header .property-price")
    price = price_el.get_text(strip=True) if price_el else ""

    # Location
    location_el = soup.select_one(".property-detail-header .property-location a")
    location = location_el.get_text(strip=True) if location_el else ""

    # Status (For Sale / For Resale / For Rent)
    status_el = soup.select_one("a.status-property-label")
    status = status_el.get_text(strip=True) if status_el else ""

    # Label (For Sale / For Rent)
    label_el = soup.select_one("a.label-property-label")
    label = label_el.get_text(strip=True) if label_el else ""

    # Property type from article classes, e.g. property_type-apartment
    article = soup.select_one("article.property-single-layout")
    property_type = ""
    amenities = []
    if article:
        for cls in article.get("class", []):
            if cls.startswith("property_type-"):
                property_type = cls.replace("property_type-", "").replace("-", " ").title()
                break

    # Amenities / Features
    for li in soup.select(".property-amenities ul li.yes"):
        text = li.get_text(strip=True)
        if text:
            amenities.append(text)

    # Overview table key/value pairs
    custom_fields = parse_overview_tables(soup)

    # Gallery images — href on <a data-elementor-lightbox-slideshow="houzing-gallery">
    image_urls = []
    for a_tag in soup.select('a[data-elementor-lightbox-slideshow="houzing-gallery"]'):
        href = a_tag.get("href", "")
        if href and href not in image_urls:
            image_urls.append(href)

    return {
        "url": url,
        "title": title,
        "price": price,
        "location": location,
        "status": status,
        "label": label,
        "propertyType": property_type,
        "amenities": amenities,
        "customFields": custom_fields,
        "imageUrls": image_urls,
    }


if __name__ == "__main__":
    BASE_URL = "https://metroprop.in/property/"
    OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "all_properties.json")

    all_urls = get_all_property_links(BASE_URL)

    all_properties = []
    for i, url in enumerate(all_urls, 1):
        print(f"[{i}/{len(all_urls)}]", end=" ")
        data = get_property_details(url)
        if data:
            all_properties.append(transform_to_firestore(data))
        # Be polite to the server
        time.sleep(0.5)

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(all_properties, f, indent=2, ensure_ascii=False)

    print(f"\nDone! Scraped {len(all_properties)} properties → {OUTPUT_PATH}")