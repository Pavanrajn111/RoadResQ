"""Central UI presentation helpers: status labels/icons and INR paise formatting."""

from __future__ import annotations

STATUS_META: dict[str, dict[str, str]] = {
    # BreakdownRequest lifecycle
    "PENDING": {
        "label": "Pending Provider",
        "icon": "bi-hourglass-split",
        "variant": "warning",
    },
    "ACCEPTED": {
        "label": "Provider Accepted",
        "icon": "bi-check-circle-fill",
        "variant": "info",
    },
    "ON_THE_WAY": {
        "label": "Provider On The Way",
        "icon": "bi-truck",
        "variant": "info",
    },
    "WORK_STARTED": {
        "label": "Work Started",
        "icon": "bi-tools",
        "variant": "info",
    },
    "COMPLETED": {
        "label": "Service Completed",
        "icon": "bi-patch-check-fill",
        "variant": "success",
    },
    "CANCELLED": {
        "label": "Cancelled",
        "icon": "bi-x-circle-fill",
        "variant": "danger",
    },
    # ProviderAttempt outcomes
    "OFFERED": {
        "label": "Awaiting Response",
        "icon": "bi-clock-history",
        "variant": "warning",
    },
    "REJECTED": {
        "label": "Rejected",
        "icon": "bi-x-octagon-fill",
        "variant": "danger",
    },
    "NO_RESPONSE": {
        "label": "Timed Out (No Response)",
        "icon": "bi-alarm",
        "variant": "neutral",
    },
    # Provider verification & availability
    "PENDING_VERIFICATION": {
        "label": "Pending Verification",
        "icon": "bi-shield-exclamation",
        "variant": "warning",
    },
    "APPROVED": {
        "label": "Verified Provider",
        "icon": "bi-shield-check",
        "variant": "success",
    },
    "SUSPENDED": {
        "label": "Suspended",
        "icon": "bi-slash-circle",
        "variant": "danger",
    },
    "AVAILABLE": {
        "label": "Available",
        "icon": "bi-circle-fill",
        "variant": "success",
    },
    "OFFLINE": {
        "label": "Offline",
        "icon": "bi-pause-circle",
        "variant": "neutral",
    },
    "BUSY": {
        "label": "Busy (Active Job)",
        "icon": "bi-briefcase-fill",
        "variant": "info",
    },
    # Quotations
    "PROPOSED": {
        "label": "Quotation Proposed",
        "icon": "bi-receipt",
        "variant": "warning",
    },
    "DECLINED": {
        "label": "Quotation Declined",
        "icon": "bi-x-circle",
        "variant": "danger",
    },
    "SUPERSEDED": {
        "label": "Superseded",
        "icon": "bi-arrow-repeat",
        "variant": "neutral",
    },
}


def get_status_meta(status: str | None) -> dict[str, str]:
    """Return central label, Bootstrap icon class, and semantic variant for a status."""
    key = (status or "").strip().upper()
    return STATUS_META.get(
        key,
        {"label": key or "Unknown", "icon": "bi-question-circle", "variant": "neutral"},
    )


def format_paise(amount_paise: int | None) -> str:
    """Format integer paise into INR display string (e.g. 25000 -> ₹250)."""
    if amount_paise is None:
        return "—"
    rupees = amount_paise / 100
    if amount_paise % 100 == 0:
        return f"₹{int(rupees):,}"
    return f"₹{rupees:,.2f}"


def format_paise_range(min_paise: int | None, max_paise: int | None) -> str:
    """Format an indicative price range clearly labelled as an estimate."""
    if min_paise is None or max_paise is None:
        return "Estimate unavailable"
    return f"Estimate {format_paise(min_paise)}–{format_paise(max_paise)}"


_CATEGORY_ICON_RULES: list[tuple[tuple[str, ...], dict[str, str]]] = [
    (
        ("puncture", "tyre", "tire", "flat"),
        {
            "icon": "bi-disc-fill",
            "short_description": "Tyre puncture & spare wheel help",
        },
    ),
    (
        ("battery", "jump", "charge"),
        {
            "icon": "bi-battery-charging",
            "short_description": "Jump-start & battery check",
        },
    ),
    (
        ("mechanic", "repair", "engine", "breakdown"),
        {
            "icon": "bi-tools",
            "short_description": "On-spot mechanical inspection",
        },
    ),
    (
        ("tow", "recovery", "flatbed"),
        {
            "icon": "bi-truck",
            "short_description": "Vehicle towing to nearest garage",
        },
    ),
    (
        ("fuel", "petrol", "diesel", "gas"),
        {
            "icon": "bi-fuel-pump-fill",
            "short_description": "Emergency fuel delivery",
        },
    ),
]


def get_service_category_meta(category_name: str | None) -> dict[str, str]:
    """Return Bootstrap icon class and short description for a service category."""
    normalized = (category_name or "").strip().lower()
    for keywords, meta in _CATEGORY_ICON_RULES:
        if any(kw in normalized for kw in keywords):
            return dict(meta)
    return {
        "icon": "bi-gear-wide-connected",
        "short_description": "Roadside assistance service",
    }


def get_vehicle_type_icon(vehicle_type: str | None) -> str:
    """Return distinct Bootstrap icon class for two-wheeler vs four-wheeler."""
    vtype = (vehicle_type or "").strip().upper()
    if vtype == "TWO_WHEELER":
        return "bi-scooter"
    if vtype == "FOUR_WHEELER":
        return "bi-car-front-fill"
    return "bi-car-front"
