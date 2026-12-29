from data.load_vendors_data import load_vendors_data

vendors = load_vendors_data("Bhopal")

assert len(vendors) > 0, "No vendors found!"

print("AI data fetching test passed!")

for vendor in vendors:
    print(vendor["name"], vendor["category"])