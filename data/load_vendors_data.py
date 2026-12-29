from supabase import create_client
from config import settings


# -----------------------------------------
# SUPABASE CONNECTION
# -----------------------------------------

supabase = create_client(
    settings.SUPABASE_URL,
    settings.SUPABASE_SERVICE_ROLE_KEY
)

CATEGORY_MAP = {
    "venue": "venue",
    "venues": "venue",
    "catering": "catering",
    "caterer": "catering",
    "caterers": "catering",
    "decoration": "decoration",
    "decorator": "decoration",
    "decorators": "decoration",
    "photography": "photography",
    "photographer": "photography",
    "photographers": "photography",
    "videographer": "photography",
    "videographers": "photography",
    "entertainment": "entertainment",
    "dj": "entertainment",
    "djs": "entertainment",
    "choreographer": "entertainment",
    "choreographers": "entertainment",
    "band": "entertainment",
    "bands": "entertainment",
    "music & entertainment": "entertainment",
    "entertainment artists": "entertainment",
}


def normalize_category(raw_category: str | None) -> str:
    """Map Supabase RDBMS category names to canonical planner categories."""
    if not raw_category:
        return ""
    cleaned = str(raw_category).strip().lower()
    return CATEGORY_MAP.get(cleaned, cleaned)


def to_number(value) -> float | None:
    """Safely convert numeric or string pricing values to float."""
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
        return num if num >= 0 else None
    except (TypeError, ValueError):
        return None


def _normalize_price_range(price_range) -> dict | None:
    if not isinstance(price_range, dict):
        return None
    min_val = to_number(price_range.get("min"))
    max_val = to_number(price_range.get("max"))
    if min_val is None and max_val is None:
        return None
    return {"min": min_val, "max": max_val}


def normalize_vendor_record(row: dict) -> dict:
    """Normalize a Supabase `vendors` row for downstream planner services."""
    raw_category = row.get("category") or ""
    normalized_category = normalize_category(raw_category)
    business_name = (row.get("business_name") or "").strip()
    contact_or_name = (row.get("name") or "").strip()
    display_name = business_name or contact_or_name or "Unknown Vendor"

    normalized = dict(row)
    normalized["name"] = display_name
    normalized["business_name"] = business_name or display_name
    normalized["raw_category"] = raw_category
    normalized["category"] = normalized_category
    normalized["city"] = (row.get("city") or "").strip()
    normalized["price_range"] = _normalize_price_range(row.get("price_range"))
    normalized["service_pricing"] = row.get("service_pricing") or {}
    normalized["service_details"] = row.get("service_details") or {}
    normalized["services"] = row.get("services") or []
    return normalized


# -----------------------------------------
# FETCH VENDOR DATA FROM SUPABASE
# -----------------------------------------

def load_vendors_data(city=None):
    """Fetch active (non-deleted) vendor records from Supabase and normalize them."""
    try:
        query = (
            supabase
            .table("vendors")
            .select("*")
            .is_("deleted_at", "null")
        )

        # Filter vendors by city if provided (matches e.g. 'Bhopal' and 'Balampur, Bhopal')
        if city and str(city).strip():
            query = query.ilike("city", f"%{str(city).strip()}%")

        response = query.execute()
        raw_vendors = response.data or []
        vendors = [normalize_vendor_record(row) for row in raw_vendors]

        print("================================")
        print("SUPABASE DATABASE CONNECTED")
        print("Total vendors fetched:", len(vendors))
        print("================================")

        return vendors

    except Exception as error:
        print("SUPABASE DATABASE ERROR:", str(error))
        raise RuntimeError(
            "Failed to fetch vendor data from Supabase."
        ) from error
