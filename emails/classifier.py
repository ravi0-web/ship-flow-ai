
# Keyword -> weight mappings for each category
TONNAGE_KEYWORDS = {'OPEN': 3,  'MV ': 5, 'M/V': 5,'M/T': 4,  'VESSEL': 3,  'DWT': 5, 'DEADWEIGHT': 5,
    'BLT': 2,'BUILT': 2, 'GRT': 2, 'NRT': 2, 'LOA': 2, 'TPC': 1, 'GRAIN': 1, 'BALE': 1,'SUPRAMAX': 3,'PANAMAX': 3,
    'HANDYSIZE': 3,'HANDYMAX': 3,'CAPESIZE': 3,'ULTRAMAX': 3,'BULK CARRIER': 3, 'TONNAGE': 4,
}

CARGO_VC_KEYWORDS = {'LOAD': 4, 'LOADING': 4, 'DISCHARGE': 4,'DISCHARGING': 4, 'LAYCAN': 5, 'L/C': 4, 'CARGO': 3, 'STEM': 3,
    'SHIPMENT': 3,'MT ': 2, 'MTS': 2, 'METRIC TON': 3, 'FOB': 2, 'CFR': 2, 'CIF': 2, 'VOYAGE': 3,'VOYAGE CHARTER': 5,
}

CARGO_TC_KEYWORDS = {'DELIVERY': 4, 'REDELIVERY': 5,'REDELY': 5, 'REDEL': 4, 'DELY': 3, 'PERIOD': 4, 'DURATION': 4,
    'MONTHS': 3, 'TIME CHARTER': 5,  'TC ': 3,'T/C': 4, 'TRIP': 3, 'TRIP TC': 5,
}

# Minimum score threshold to classify (otherwise UNKNOWN)
SCORE_THRESHOLD = 10


def _score_text(text: str, keywords: dict) -> int:
    """Score text against a keyword dictionary."""
    text_upper = text.upper()
    total = 0
    for keyword, weight in keywords.items():
        # Count occurrences (but cap at 3 to avoid over-counting)
        count = min(text_upper.count(keyword), 3)
        total += count * weight
    return total


def classify_email(subject: str, body: str) -> str:
    """
    Classify an email based on subject and body content.

    Returns one of: 'TONNAGE', 'CARGO_VC', 'CARGO_TC', 'UNKNOWN'
    """
    # Combine subject (weighted higher) and body
    combined_text = (subject + ' ' + subject + ' ' + body)

    scores = {
        'TONNAGE': _score_text(combined_text, TONNAGE_KEYWORDS),
        'CARGO_VC': _score_text(combined_text, CARGO_VC_KEYWORDS),
        'CARGO_TC': _score_text(combined_text, CARGO_TC_KEYWORDS),
    }

    # Get the highest scoring category
    best_category = max(scores, key=scores.get)
    best_score = scores[best_category]

    # If the best score is below threshold, classify as UNKNOWN
    if best_score < SCORE_THRESHOLD:
        return 'UNKNOWN'

    return best_category
