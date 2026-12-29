from data.load_vendors_data import (
    load_vendors_data,
    normalize_category,
    to_number,
)


def _first_number(*values) -> float | None:
    for value in values:
        num = to_number(value)
        if num is not None:
            return num
    return None


def filter_eligible_vendors(
    category,
    city,
    guest_count,
    wedding_days,
    vendors=None
):
    # Fetch from Supabase only if records were not supplied
    if vendors is None:
        vendors = load_vendors_data(city=city)

    target_category = normalize_category(category)
    target_city = (city or "").strip().lower()
    eligible_vendors = []

    for vendor in vendors:
        vendor_category = normalize_category(vendor.get("category"))
        vendor_city = (vendor.get("city") or "").strip().lower()

        city_matches = (
            vendor_city == target_city
            or (bool(target_city) and target_city in vendor_city)
        )

        if vendor_category == target_category and city_matches:
            capacity = vendor.get("max_guest_capacity")
            max_days = vendor.get("max_service_days")

            capacity_valid = (
                capacity is None or capacity >= guest_count
            )

            days_valid = (
                max_days is None or max_days >= wedding_days
            )

            if capacity_valid and days_valid:
                eligible_vendors.append(vendor)

    return eligible_vendors


def calculate_vendor_cost(vendor, wedding_request) -> float | None:
    category = normalize_category(vendor.get("category"))
    service_pricing = vendor.get("service_pricing") or {}
    service_details = vendor.get("service_details") or {}
    price_range = vendor.get("price_range") or {}
    range_price = _first_number(price_range.get("min"), price_range.get("max"))

    if category == "catering":
        per_plate = _first_number(
            vendor.get("price_per_plate"),
            service_pricing.get("price_per_plate"),
        )
        if per_plate is not None:
            return wedding_request.guest_count * wedding_request.wedding_days * per_plate

        per_event = _first_number(
            service_pricing.get("price_per_day"),
            service_pricing.get("price_per_event"),
        )
        if per_event is not None:
            return wedding_request.wedding_days * per_event

        package = _first_number(
            service_pricing.get("package_price"),
            service_pricing.get("starting_price"),
        )
        if package is not None:
            return package

        if range_price is not None:
            # Small values (< 5000) in Supabase price_range represent per-plate rates
            if range_price < 5000:
                return wedding_request.guest_count * wedding_request.wedding_days * range_price
            return wedding_request.wedding_days * range_price

        return None

    elif category == "venue":
        per_day = _first_number(
            vendor.get("price_per_day"),
            service_pricing.get("price_per_day"),
            service_pricing.get("starting_price"),
            range_price,
        )
        if per_day is not None:
            return wedding_request.wedding_days * per_day

        return _first_number(service_pricing.get("package_price"))

    elif category == "photography":
        pricing_type = str(service_details.get("photography_pricing_type") or "").lower()
        per_day = _first_number(service_pricing.get("price_per_function_day"))
        package = _first_number(
            vendor.get("package_price"),
            service_pricing.get("package_price"),
        )

        if ("per function" in pricing_type or "per day" in pricing_type) and per_day is not None:
            return wedding_request.wedding_days * per_day

        if package is not None:
            return package

        if per_day is not None:
            return wedding_request.wedding_days * per_day

        return _first_number(service_pricing.get("starting_price"), range_price)

    elif category == "decoration":
        per_event = _first_number(
            vendor.get("price_per_event"),
            service_pricing.get("price_per_event"),
        )
        if per_event is not None:
            return wedding_request.wedding_days * per_event

        decorator_pkg = _first_number(service_pricing.get("starting_decorator_price"))
        if decorator_pkg is not None:
            return decorator_pkg

        base_price = _first_number(service_pricing.get("starting_price"), range_price)
        if base_price is not None:
            return wedding_request.wedding_days * base_price

        return None

    elif category == "entertainment":
        per_perf = _first_number(
            vendor.get("price_per_performance"),
            service_pricing.get("price_per_performance"),
        )
        if per_perf is not None:
            return wedding_request.wedding_days * per_perf

        choreo_type = str(service_details.get("choreo_pricing_type") or "").lower()
        per_session = _first_number(service_pricing.get("price_per_session"))
        if "session" in choreo_type and per_session is not None:
            return per_session

        base_price = _first_number(
            per_session,
            service_pricing.get("starting_price"),
            range_price,
        )
        if base_price is not None:
            return wedding_request.wedding_days * base_price

        return None

    else:
        raise ValueError(
            f"Unsupported vendor category: {category}"
        )


def calculate_baseline_costs(wedding_request):

    categories = [
        "venue",
        "catering",
        "decoration",
        "photography",
        "entertainment"
    ]

    baseline_data = {}

    # Fetch all active vendors for this city from Supabase ONCE
    all_vendors = load_vendors_data(
        city=wedding_request.city
    )

    print(f"Total vendors fetched for {wedding_request.city}: {len(all_vendors)}")

    for category in categories:

        eligible_vendors = filter_eligible_vendors(
            category=category,
            city=wedding_request.city,
            guest_count=wedding_request.guest_count,
            wedding_days=wedding_request.wedding_days,
            vendors=all_vendors
        )

        vendors_with_cost = []

        for vendor in eligible_vendors:

            estimated_cost = calculate_vendor_cost(
                vendor,
                wedding_request
            )

            if estimated_cost is None:
                continue

            vendors_with_cost.append({
                **vendor,
                "estimated_cost": round(estimated_cost, 2)
            })

        vendors_with_cost.sort(
            key=lambda vendor: vendor["estimated_cost"]
        )

        if not vendors_with_cost:
            raise ValueError(
                f"No eligible vendors found for category: {category}"
            )

        baseline_vendor = vendors_with_cost[0]

        baseline_data[category] = {
            "eligible_vendors": vendors_with_cost,
            "baseline_vendor": baseline_vendor,
            "baseline_cost": baseline_vendor["estimated_cost"]
        }

        print(
            f"{category}: {len(vendors_with_cost)} eligible vendors | "
            f"Baseline cost: {baseline_vendor['estimated_cost']}"
        )

    return baseline_data
