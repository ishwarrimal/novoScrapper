"""
Transforms data/all_properties.json (scraped format) into
the Firestore document format and writes it back in-place.
"""

import json
import uuid
import re
import os
from datetime import datetime, timezone

INPUT  = os.path.join(os.path.dirname(__file__), "..", "data", "all_properties.json")
OUTPUT = INPUT   # overwrite in-place

AGENT_ID = "0ONAEDFCgkOj99lNmXKzVl0zrc43"
ORG_ID   = "uX3SJdFLjjaXmfss6DJt"
USER_ID  = "0ONAEDFCgkOj99lNmXKzVl0zrc43"

NOW = datetime.now(timezone.utc).isoformat()


def parse_price(price_str) -> int:
    """Convert price strings like '2.1 Cr', '80 Lacks', '45000' to int INR."""
    if not price_str:
        return 0
    if isinstance(price_str, (int, float)):
        return int(price_str)
    s = price_str.lower().strip()
    # Strip noise words
    s = re.sub(r'\s*(onwards|only|\+m)\s*', '', s).strip()

    cr = re.search(r'([\d.]+)\s*cr', s)
    if cr:
        return int(float(cr.group(1)) * 1_00_00_000)

    lakh = re.search(r'([\d.]+)\s*(?:lakh|lac|lacks|l\b)', s)
    if lakh:
        return int(float(lakh.group(1)) * 1_00_000)

    num = re.search(r'^[\d,]+', s)
    if num:
        return int(num.group(0).replace(',', ''))

    return 0


def extract_area(custom_fields: list) -> int:
    """Pull sqft area from customFields rows."""
    target_keys = [
        "built up area", "builtup area", "carpet area",
        "super built up area", "total land area",
        "size in sq ft", "size in sqft", "area",
    ]
    for field in custom_fields:
        key = field.get("key", "").lower()
        val = field.get("value", "")
        if any(tk in key for tk in target_keys):
            nums = re.findall(r'[\d]+', val.replace(',', ''))
            if nums:
                return int(nums[0])
    return 0


def derive_property_for(status: str, label: str) -> str:
    combined = f"{status} {label}".lower()
    return "rent" if "rent" in combined else "sale"


def transform(prop: dict) -> dict:
    custom_fields = list(prop.get("customFields", []))
    status = prop.get("status", "")
    label  = prop.get("label", "")
    loc    = prop.get("location") or None

    # Move extra fields into customFields
    url = prop.get("url", "")
    if url:
        custom_fields.append({"key": "url", "value": url})

    amenities = prop.get("amenities", [])
    if amenities:
        custom_fields.append({"key": "amenities", "value": ", ".join(amenities)})

    return {
        "additionalNotes": None,
        "agentId":         AGENT_ID,
        "areaSize":        extract_area(custom_fields),
        "areaUnit":        "sqft",
        "createdAt":       NOW,
        "customFields":    custom_fields,
        "description":     None,
        "locality":        None,
        "location":        loc,
        "mediaUrls":       prop.get("imageUrls") or prop.get("mediaUrls") or [],
        "orgId":           ORG_ID,
        "ownerName":       None,
        "ownerNumber":     None,
        "price":           parse_price(prop.get("price", "")),
        "propertyFor":     derive_property_for(status, label),
        "propertyType":    (prop.get("propertyType") or "").lower() or None,
        "shareToken":      str(uuid.uuid4()),
        "title":           prop.get("title", ""),
        "updatedAt":       NOW,
        "userId":          USER_ID,
    }


if __name__ == "__main__":
    with open(INPUT, "r", encoding="utf-8") as f:
        data = json.load(f)

    transformed = [transform(p) for p in data]

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(transformed, f, indent=2, ensure_ascii=False)

    print(f"Transformed {len(transformed)} properties → {OUTPUT}")
