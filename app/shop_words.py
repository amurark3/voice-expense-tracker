"""What a well-known shop sells. The phone gets the same words, so that no name has to be sent to ask."""
import re

RULES = {
    "groceries": "blinkit|zepto|bigbasket|big basket|dmart|d mart|instamart|jiomart|kirana",
    "eating_out": "swiggy|zomato|dominos|mcdonalds|kfc|restaurant|dhaba",
    "local_travel": "ola|uber|rapido|metro|fastag|namma yatri",
    "fuel": "indian oil|indianoil|iocl|hpcl|bpcl|bharat petroleum|petrol",
    "trips": "irctc|makemytrip|indigo|redbus",
    "health": "apollo|pharmeasy|medplus|pharmacy|hospital",
    "recharge_internet": "airtel|jio|bsnl|recharge",
    "clothes_shopping": "myntra|ajio|flipkart|amazon|meesho",
    "chai_snacks": "chaayos|chai|tea|coffee",
    "entertainment": "netflix|spotify|bookmyshow|hotstar",
}


def category(name, learned):
    """What the person chose for this name before, else what is known about the shop, else None."""
    name = name.casefold()
    if name in learned:
        return learned[name]
    return next((key for key, words in RULES.items() if re.search(r"\b(" + words + r")\b", name)), None)
