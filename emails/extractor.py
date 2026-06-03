"""
Regex-based data extraction from shipping emails.
Extracts structured vessel, cargo VC, and cargo TC data from free-text emails.
"""

import re


def _clean(value: str) -> str:
    """Clean extracted text: strip whitespace, normalize spaces."""
    if not value:
        return ''
    value = re.sub(r'\s+', ' ', value).strip()
    # Remove trailing punctuation
    value = value.rstrip('.,;:-/')
    return value.strip()


def _title_case(value: str) -> str:
    """Convert to title case for port/location names."""
    cleaned = _clean(value)
    if not cleaned:
        return ''
    return cleaned.title()


def _parse_int(value: str) -> int:
    """Parse integer from string, removing commas and dots used as thousands separators."""
    if not value:
        return None
    cleaned = re.sub(r'[,\s]', '', value)
    # Handle dots as thousands separator (e.g., 56.564 -> 56564)
    if '.' in cleaned:
        parts = cleaned.split('.')
        if len(parts) == 2 and len(parts[1]) == 3:
            cleaned = ''.join(parts)
        else:
            # Treat as decimal, take integer part
            cleaned = parts[0]
    try:
        return int(cleaned)
    except (ValueError, TypeError):
        return None


def _detect_vessel_type(text: str) -> str:
    """Detect vessel type from text."""
    text_upper = text.upper()
    vessel_types = [
        ('BULK CARRIER', 'Bulk Carrier'),
        ('BULKER', 'Bulk Carrier'),
        ('TANKER', 'Tanker'),
        ('CONTAINER', 'Container'),
        ('GENERAL CARGO', 'General Cargo'),
        ('MPP', 'Multi Purpose'),
        ('MULTI PURPOSE', 'Multi Purpose'),
        ('SUPRAMAX', 'Supramax'),
        ('ULTRAMAX', 'Ultramax'),
        ('PANAMAX', 'Panamax'),
        ('HANDYSIZE', 'Handysize'),
        ('HANDYMAX', 'Handymax'),
        ('CAPESIZE', 'Capesize'),
        ('KAMSARMAX', 'Kamsarmax'),
    ]
    for keyword, vtype in vessel_types:
        if keyword in text_upper:
            return vtype
    return ''


def _detect_cargo_name(text: str) -> str:
    """Detect common cargo names from text."""
    text_upper = text.upper()
    cargoes = [
        'IRON ORE', 'COAL', 'STEAM COAL', 'COKING COAL', 'PETCOKE',
        'GRAIN', 'WHEAT', 'CORN', 'SOYBEAN', 'SOYBEANS', 'RICE', 'BARLEY',
        'CEMENT', 'CLINKER', 'SUGAR', 'RAW SUGAR',
        'STEEL COILS', 'STEEL', 'HR COILS', 'STEEL PRODUCTS',
        'FERTILIZER', 'UREA', 'DAP', 'MOP', 'SULPHUR',
        'BAUXITE', 'NICKEL ORE', 'MANGANESE ORE', 'CHROME ORE',
        'LIMESTONE', 'GYPSUM', 'SALT',
        'LOGS', 'WOODCHIPS', 'WOOD CHIPS', 'LUMBER',
        'ALUMINA', 'COPPER CONCENTRATE', 'ZINC CONCENTRATE',
    ]
    for cargo in cargoes:
        if cargo in text_upper:
            return cargo.title()
    return ''


def extract_tonnage(text: str) -> dict:
    """
    Extract vessel/tonnage data from email text.

    Returns dict with keys: vessel_name, dwt, open_port, open_date, vessel_type, account_name
    """
    result = {
        'vessel_name': '',
        'dwt': None,
        'open_port': '',
        'open_date': '',
        'vessel_type': '',
        'account_name': '',
    }

    text_upper = text.upper()

    # Vessel name extraction
    # Pattern 1: MV/MT/M/V/M/T followed by name
    patterns_name = [
        r'(?:MV|MT|M/V|M/T)\s+([A-Z][A-Z\s]{2,30}?)(?:\s*\n|\s*DWT|\s*-|\s*,|\s*\()',
        r'(?:MV|MT|M/V|M/T)[\s.:/-]+([A-Z][A-Z\s]{2,30})',
        r'(?:VESSEL)[\s.:/-]+([A-Z][A-Z\s]{2,30})',
    ]
    for pattern in patterns_name:
        match = re.search(pattern, text_upper)
        if match:
            name = _clean(match.group(1))
            # Remove trailing vessel type words if present
            for suffix in ['BULK CARRIER', 'TANKER', 'CONTAINER', 'SUPRAMAX', 'PANAMAX',
                           'HANDYSIZE', 'ULTRAMAX', 'CAPESIZE', 'HANDYMAX', 'KAMSARMAX']:
                name = re.sub(rf'\s*{suffix}\s*$', '', name, flags=re.IGNORECASE)
            result['vessel_name'] = _clean(name)
            break

    # DWT extraction
    dwt_match = re.search(r'(?:DWT|DEADWEIGHT)[\s.:/-]*(\d[\d,.]*)', text_upper)
    if dwt_match:
        result['dwt'] = _parse_int(dwt_match.group(1))

    # Open port extraction
    open_patterns = [
        r'(?:OPEN|OPN|SPOT)\s+(?:AT\s+)?([A-Z][A-Za-z\s]{2,25}?)(?:\s*\n|\s*-|\s*,|\s*O/?A)',
        r'(?:OPEN|OPN|SPOT)[\s.:/-]+([A-Z][A-Za-z\s]{2,25})',
    ]
    for pattern in open_patterns:
        match = re.search(pattern, text_upper)
        if match:
            port = _clean(match.group(1))
            # Remove date-like content that may have leaked in
            port = re.sub(r'\d+.*$', '', port).strip()
            result['open_port'] = _title_case(port)
            break

    # Open date extraction
    date_patterns = [
        r'(?:O/?A|OPEN ABOUT|ETA|READY)[\s.:/-]+([\dA-Za-z\s/-]{3,25}?)(?:\s*\n|$)',
        r'(?:O/?A|OPEN ABOUT|ETA|READY)[\s.:/-]+([\dA-Za-z\s/-]+?)(?:\n|$)',
    ]
    for pattern in date_patterns:
        match = re.search(pattern, text_upper)
        if match:
            result['open_date'] = _clean(match.group(1))
            break

    # Vessel type
    result['vessel_type'] = _detect_vessel_type(text)

    # Account name extraction
    account_patterns = [
        r'(?:OWNERS?|ACCT|ACCOUNT|CHARTERERS?)[\s.:/-]+([A-Za-z\s]+?)(?:\s*\n|$)',
        r'(?:BEST REGARDS|REGARDS|BR|RGDS),?\s*\n\s*([A-Za-z\s]+?)(?:\s*\n|$)',
    ]
    for pattern in account_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = _clean(match.group(1))
            if len(name) > 2 and len(name) < 50:
                result['account_name'] = name.strip()
                break

    return result


def extract_cargo_vc(text: str) -> dict:
    """
    Extract voyage charter cargo data from email text.

    Returns dict with keys: account_name, cargo_name, load_port, discharge_port, laycan, quantity, cargo_type
    """
    result = {
        'account_name': '',
        'cargo_name': '',
        'load_port': '',
        'discharge_port': '',
        'laycan': '',
        'quantity': None,
        'cargo_type': 'VC',
    }

    text_upper = text.upper()

    # Cargo name - try explicit pattern first, then detection
    cargo_patterns = [
        r'(?:CARGO|COMMODITY)[\s.:/-]+([A-Z][A-Za-z\s]+?)(?:\s*\n|\s*-|\s*,|$)',
    ]
    for pattern in cargo_patterns:
        match = re.search(pattern, text_upper)
        if match:
            result['cargo_name'] = _title_case(match.group(1))
            break
    if not result['cargo_name']:
        result['cargo_name'] = _detect_cargo_name(text)

    # Quantity extraction
    qty_patterns = [
        r'(\d[\d,.]*)\s*(?:MT|MTS|METRIC TON|WMT|DMT)',
        r'(?:ABT|ABOUT|APPROX)[\s.]*(\d[\d,.]*)\s*(?:MT|MTS)',
        r'(?:QTY|QUANTITY)[\s.:/-]*(\d[\d,.]*)',
    ]
    for pattern in qty_patterns:
        match = re.search(pattern, text_upper)
        if match:
            result['quantity'] = _parse_int(match.group(1))
            break

    # Load port
    load_patterns = [
        r'(?:LOAD|LOADING|LDG)[\s.:/-]+(?:PORT\s+)?([A-Z][A-Za-z\s]+?)(?:\s*\n|\s*TO\s|\s*-|\s*,|$)',
        r'(?:LOAD|LOADING|LDG)[\s.:/-]+([A-Z][A-Za-z\s]+?)(?:\n|$)',
    ]
    for pattern in load_patterns:
        match = re.search(pattern, text_upper)
        if match:
            port = _clean(match.group(1))
            port = re.sub(r'\d+.*$', '', port).strip()
            result['load_port'] = _title_case(port)
            break

    # Discharge port
    disch_patterns = [
        r'(?:DISCH|DISCHARGE|DISCHARGING|DCHG)[\s.:/-]+(?:PORT\s+)?([A-Z][A-Za-z\s]+?)(?:\s*\n|\s*,|$)',
        r'(?:DISCH|DISCHARGE|DISCHARGING|DCHG)[\s.:/-]+([A-Z][A-Za-z\s]+?)(?:\n|$)',
    ]
    for pattern in disch_patterns:
        match = re.search(pattern, text_upper)
        if match:
            port = _clean(match.group(1))
            port = re.sub(r'\d+.*$', '', port).strip()
            result['discharge_port'] = _title_case(port)
            break

    # Laycan
    laycan_patterns = [
        r'(?:LAYCAN|L/?C|LAYDAY)[\s.:/-]+([\dA-Za-z\s/-]+?)(?:\s*\n|$)',
    ]
    for pattern in laycan_patterns:
        match = re.search(pattern, text_upper)
        if match:
            result['laycan'] = _clean(match.group(1))
            break

    # Account name
    account_patterns = [
        r'(?:CHARTERERS?|ACCT|ACCOUNT|SHIPPERS?)[\s.:/-]+([A-Za-z\s]+?)(?:\s*\n|$)',
        r'(?:BEST REGARDS|REGARDS|BR|RGDS),?\s*\n\s*([A-Za-z\s]+?)(?:\s*\n|$)',
    ]
    for pattern in account_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = _clean(match.group(1))
            if 2 < len(name) < 50:
                result['account_name'] = name.strip()
                break

    return result


def extract_cargo_tc(text: str) -> dict:
    """
    Extract time charter cargo data from email text.

    Returns dict with keys: account_name, cargo_name, delivery_port, redelivery_port,
                            duration, laycan, cargo_type
    """
    result = {
        'account_name': '',
        'cargo_name': '',
        'delivery_port': '',
        'redelivery_port': '',
        'duration': '',
        'laycan': '',
        'cargo_type': 'TC',
    }

    text_upper = text.upper()

    # Cargo / intention
    cargo_patterns = [
        r'(?:CARGO|COMMODITY|INTENTION)[\s.:/-]+([A-Z][A-Za-z\s]+?)(?:\s*\n|\s*-|\s*,|$)',
    ]
    for pattern in cargo_patterns:
        match = re.search(pattern, text_upper)
        if match:
            result['cargo_name'] = _title_case(match.group(1))
            break
    if not result['cargo_name']:
        result['cargo_name'] = _detect_cargo_name(text)

    # Delivery port
    dely_patterns = [
        r'(?:DELIVERY|DELY|DEL)[\s.:/-]+(?:PORT\s+)?([A-Z][A-Za-z\s]+?)(?:\s*\n|\s*-|\s*,|$)',
    ]
    for pattern in dely_patterns:
        match = re.search(pattern, text_upper)
        if match:
            port = _clean(match.group(1))
            port = re.sub(r'\d+.*$', '', port).strip()
            result['delivery_port'] = _title_case(port)
            break

    # Redelivery port
    redely_patterns = [
        r'(?:REDELIVERY|REDELY|REDEL)[\s.:/-]+(?:PORT\s+)?([A-Z][A-Za-z\s]+?)(?:\s*\n|\s*-|\s*,|$)',
    ]
    for pattern in redely_patterns:
        match = re.search(pattern, text_upper)
        if match:
            port = _clean(match.group(1))
            port = re.sub(r'\d+.*$', '', port).strip()
            result['redelivery_port'] = _title_case(port)
            break

    # Duration
    duration_patterns = [
        r'(?:DURATION|PERIOD|ABOUT)[\s.:/-]+([\dA-Za-z\s+/-]+?)(?:\s*\n|$)',
    ]
    for pattern in duration_patterns:
        match = re.search(pattern, text_upper)
        if match:
            result['duration'] = _clean(match.group(1))
            break

    # Laycan
    laycan_patterns = [
        r'(?:LAYCAN|L/?C|LAYDAY|DATES?)[\s.:/-]+([\dA-Za-z\s/-]+?)(?:\s*\n|$)',
    ]
    for pattern in laycan_patterns:
        match = re.search(pattern, text_upper)
        if match:
            result['laycan'] = _clean(match.group(1))
            break

    # Account name
    account_patterns = [
        r'(?:CHARTERERS?|ACCT|ACCOUNT|OPERATORS?)[\s.:/-]+([A-Za-z\s]+?)(?:\s*\n|$)',
        r'(?:BEST REGARDS|REGARDS|BR|RGDS),?\s*\n\s*([A-Za-z\s]+?)(?:\s*\n|$)',
    ]
    for pattern in account_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = _clean(match.group(1))
            if 2 < len(name) < 50:
                result['account_name'] = name.strip()
                break

    return result
