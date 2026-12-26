from .models import Plan

# Placeholder prices: edit them in the admin area before launch.
PLANS = [
    {"code": "pro-monthly", "name": "Pro Monthly", "description": "Unlimited AI interviews, reports and PDF export.",
     "price_minor": 49900, "period_days": 30, "interviews_per_period": None, "sort_order": 1},
    {"code": "pro-yearly", "name": "Pro Yearly", "description": "Everything in Pro, billed yearly.",
     "price_minor": 499000, "period_days": 365, "interviews_per_period": None, "sort_order": 2},
]


def seed_plans():
    created = 0
    for p in PLANS:
        _, was_created = Plan.objects.get_or_create(code=p["code"], defaults=p)
        created += was_created
    return {"plans_created": created}
