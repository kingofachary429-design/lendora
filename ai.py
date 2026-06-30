import random


# Category-wise rental price adjustment
CATEGORY_MULTIPLIERS = {
    "Electronics": 1.20,
    "Vehicles": 1.35,
    "Furniture": 1.10,
    "Fashion": 0.90,
    "Books": 0.80,
    "Sports": 1.05,
    "Tools": 1.15,
    "Others": 1.00
}


def suggest_price(category, price):
    """
    Returns an AI-inspired suggested rental price.
    """

    try:
        price = float(price)
    except (ValueError, TypeError):
        return "Invalid Price"

    multiplier = CATEGORY_MULTIPLIERS.get(category, 1.00)

    suggested = round(price * multiplier, 2)

    return suggested


def recommend_items(category):
    """
    Returns recommended categories.
    """

    recommendations = {
        "Electronics": [
            "Laptop",
            "Camera",
            "Projector",
            "Drone"
        ],

        "Vehicles": [
            "Bike",
            "Scooter",
            "Car"
        ],

        "Furniture": [
            "Chair",
            "Table",
            "Sofa"
        ],

        "Fashion": [
            "Suit",
            "Blazer",
            "Wedding Dress"
        ]
    }

    return recommendations.get(category, [])


def generate_description(item_name, category):
    """
    AI-style product description.
    """

    return (
        f"{item_name} is a high-quality {category.lower()} product "
        "available for rent through LENDORA. "
        "Well maintained, affordable, and ready for immediate booking."
    )


def fraud_score():
    """
    Dummy fraud score (0-100).
    Later replace with ML model.
    """

    return random.randint(1, 100)


def trust_badge(score):

    if score >= 80:
        return "Highly Trusted"

    elif score >= 60:
        return "Trusted"

    elif score >= 40:
        return "Medium Risk"

    return "High Risk"
def recommend_items(category, all_items):

    recommendations = []

    for item in all_items:

        if item["category"] == category:

            recommendations.append(item)

    return recommendations[:6]