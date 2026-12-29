
from config import settings
from data.load_vendors_data import load_vendors_data

print("\n========== SUPABASE CONNECTION TEST ==========")

# 1. Check credentials without displaying secrets
print("Project URL loaded:", bool(settings.SUPABASE_URL))
print(
    "Supabase key loaded:",
    bool(settings.SUPABASE_SERVICE_ROLE_KEY)
)

try:
    # 2. Fetch actual database records
    vendors = load_vendors_data()

    print("\nSUCCESS: Supabase database connection working!")
    print("Total vendor records fetched:", len(vendors))

    # 3. Display limited, non-sensitive information
    for vendor in vendors[:5]:
        print(
            "Vendor:", vendor.get("name"),
            "| Category:", vendor.get("category"),
            "| City:", vendor.get("city")
        )

except Exception as error:
    print("\nDATABASE CONNECTION FAILED")
    print("Error type:", type(error).__name__)
    print("Check your credentials, table name and database configuration.")

print("\n==============================================")
