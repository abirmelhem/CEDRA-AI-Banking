"""Reproducible synthetic transaction generation — no real customer records."""
from __future__ import annotations
import numpy as np

FEATURE_NAMES = (
    "log_amount_ratio", "new_device", "foreign_location",
    "recent_attempts", "late_night",
)

def generate_transactions(n: int = 18000, seed: int = 52):
    rng = np.random.default_rng(seed)
    ratio = np.clip(rng.lognormal(0, .95, n), .03, 30)
    device = rng.binomial(1, .13, n)
    location = rng.binomial(1, .12, n)
    velocity = rng.poisson(.9, n).clip(0, 8)
    night = rng.binomial(1, .22, n)
    X = np.column_stack([np.log1p(ratio), device, location, velocity, night])
    # Simulated risk mechanism with stochastic labels and interactions.
    logits = -5.5 + 1.4*X[:,0] + 1.8*device + 1.65*location + .72*velocity + .5*night
    logits += 1.05*device*location + .55*(velocity>=3)*device
    y = rng.binomial(1, 1/(1+np.exp(-logits)))
    return X, y

MERCHANT_CORPUS = {
    "Groceries": ["spinneys grocery", "supermarket groceries", "local market vegetables", "grocery store", "fresh produce", "food market", "carrefour supermarket", "fruit shop"],
    "Transport": ["connex bus ticket", "taxi fare", "fuel station", "parking meter", "transport bus", "uber ride", "gas fuel", "connex trip"],
    "Education": ["aub tuition", "bau university", "university payment", "education course", "tuition fees", "school books", "university print shop", "school registration"],
    "Dining": ["coffee house", "cafe coffee", "restaurant dining", "bakery bread", "pizza restaurant", "coffee shop", "fast food", "cafe lunch"],
    "Shopping": ["online shopping", "international electronics store", "clothing shop", "shopping mall", "amazon store", "local bookshop", "fashion store", "electronics purchase"],
    "Other": ["touch recharge", "mobile recharge", "phone bill", "insurance payment", "utility bill", "internet service", "telecom recharge", "medical clinic"],
}
