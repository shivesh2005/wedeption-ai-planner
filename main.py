
from pathlib import Path
import json

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from schemas.wedding import WeddingRequest
from services.vendor_service import calculate_baseline_costs
from services.budget_service import calculate_budget
from services.llm_service import (
    generate_budget_weights,
    get_llm_response
)

# --------------------------------------------------
# 1. FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="AI Wedding Planner",
    description="AI-powered wedding budget and vendor planning API",
    version="1.0.0"
)

# Get the project root directory
BASE_DIR = Path(__file__).resolve().parent

# Existing HTML frontend path
FRONTEND_PATH = BASE_DIR / "wedplan_frontend.html"


# --------------------------------------------------
# 2. SERVE EXISTING FRONTEND
# --------------------------------------------------

@app.get("/")
def serve_frontend():

    if not FRONTEND_PATH.exists():
        raise HTTPException(
            status_code=404,
            detail="Frontend HTML file not found."
        )

    return FileResponse(
        path=str(FRONTEND_PATH),
        media_type="text/html"
    )


# --------------------------------------------------
# 3. GENERATE WEDDING PLAN
# --------------------------------------------------

def generate_wedding_plan(request: WeddingRequest):

    print("\n========== WEDDING REQUEST RECEIVED ==========")

    print("City:", request.city)
    print("Budget:", request.total_budget)
    print("Guests:", request.guest_count)
    print("Wedding Days:", request.wedding_days)

    # ----------------------------------------------
    # STEP 1: FETCH VENDORS AND CALCULATE BASELINES
    # ----------------------------------------------

    print("\nFetching vendor data...")

    baseline_data = calculate_baseline_costs(
        wedding_request=request
    )

    print("Vendor baseline calculation completed.")

    # ----------------------------------------------
    # STEP 2: PREPARE USER PRIORITIES
    # ----------------------------------------------

    priorities = {
        "venue": request.venue_priority,
        "catering": request.catering_priority,
        "decoration": request.decoration_priority,
        "photography": request.photography_priority,
        "entertainment": request.entertainment_priority
    }

    # ----------------------------------------------
    # STEP 3: GENERATE BUDGET WEIGHTS
    # ----------------------------------------------

    print("\nGenerating budget weights using Groq AI...")

    weights = generate_budget_weights(priorities)

    # ----------------------------------------------
    # STEP 4: CALCULATE BUDGET ALLOCATION
    # ----------------------------------------------

    print("\nCalculating category-wise budget...")

    calculated_budget = calculate_budget(
        total_budget=request.total_budget,
        baseline_data=baseline_data,
        weights=weights
    )

    # ----------------------------------------------
    # STEP 5: FILTER SUITABLE VENDORS
    # ----------------------------------------------

    def summarize_vendor(vendor: dict | None, compact: bool = False) -> dict | None:
        if not vendor:
            return None
        if compact:
            summary = {
                "name": vendor.get("name"),
                "estimated_cost": vendor.get("estimated_cost"),
                "phone": vendor.get("phone"),
                "address": vendor.get("business_address"),
            }
            return {k: v for k, v in summary.items() if v not in (None, "")}
        summary = {
            "name": vendor.get("name"),
            "category": vendor.get("raw_category") or vendor.get("category"),
            "estimated_cost": vendor.get("estimated_cost"),
            "phone": vendor.get("phone"),
            "address": vendor.get("business_address"),
            "verified": vendor.get("verified"),
        }
        if vendor.get("short_desc"):
            summary["short_desc"] = str(vendor["short_desc"])[:80]
        if vendor.get("deals"):
            summary["deals"] = vendor["deals"]
        if vendor.get("years_experience") is not None:
            summary["years_experience"] = vendor["years_experience"]
        return {k: v for k, v in summary.items() if v not in (None, "", [], {})}

    category_details = {}

    for category, budget in calculated_budget.items():

        vendor_info = baseline_data.get(category, {})

        eligible_vendors = vendor_info.get(
            "eligible_vendors", []
        )

        suitable_vendors = [
            vendor
            for vendor in eligible_vendors
            if vendor["estimated_cost"] <= budget
        ]

        # Prioritize verified and higher-ranked vendors closest to budget, keeping payload under Groq TPM limit
        suitable_vendors.sort(
            key=lambda v: (
                not bool(v.get("verified")),
                -(v.get("priority_rank") or 0),
                budget - v["estimated_cost"],
            )
        )

        category_details[category] = {
            "allocated_budget": budget,
            "baseline_cost": vendor_info.get("baseline_cost", 0),
            "baseline_vendor": summarize_vendor(vendor_info.get("baseline_vendor"), compact=True),
            "suitable_vendors": [summarize_vendor(v) for v in suitable_vendors[:4]]
        }

    # ----------------------------------------------
    # STEP 6: PREPARE FINAL AI INPUT
    # ----------------------------------------------

    final_dict = {
        "city": request.city,
        "total_budget": request.total_budget,
        "guest_count": request.guest_count,
        "wedding_days": request.wedding_days,
        "category_details": category_details
    }

    print("\n========== DATA SENT TO GROQ AI ==========")

    print(
        json.dumps(
            final_dict,
            indent=4,
            ensure_ascii=False,
            default=str
        )
    )

    # ----------------------------------------------
    # STEP 7: GENERATE FINAL WEDDING PLAN
    # ----------------------------------------------

    print("\nGenerating final wedding plan...")

    llm_output = get_llm_response(final_dict)

    print("\nWedding plan generated successfully!")

    return {
        "wedding_plan": llm_output
    }


# --------------------------------------------------
# 4. FRONTEND API ENDPOINT
# --------------------------------------------------

@app.post("/generate-wedding-plan")
def create_wedding_plan(request: WeddingRequest):

    try:

        result = generate_wedding_plan(request)

        return result

    except ValueError as error:

        print("Validation error:", error)

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        print("Error generating wedding plan:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="An internal error occurred while generating the wedding plan."
        )


# --------------------------------------------------
# 5. HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health_check():

    return {
        "status": "running",
        "application": "AI Wedding Planner",
        "frontend_exists": FRONTEND_PATH.exists()
    }
