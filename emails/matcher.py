"""
Vessel-cargo matching engine.
Matches available vessels with cargo enquiries based on size, region, and date compatibility.
"""

from datetime import timedelta

from django.utils import timezone

from .models import Vessel, CargoVC, CargoTC, Match


# Region mapping for port proximity matching
REGIONS = {
    'EAST_ASIA': [
        'CHINA', 'XIAMEN', 'SHANGHAI', 'QINGDAO', 'NINGBO', 'TIANJIN',
        'GUANGZHOU', 'DALIAN', 'JAPAN', 'TOKYO', 'OSAKA', 'KOREA',
        'BUSAN', 'INCHEON', 'ZHOUSHAN', 'RIZHAO', 'LIANYUNGANG',
    ],
    'SE_ASIA': [
        'SINGAPORE', 'JAKARTA', 'SURABAYA', 'MANILA', 'HO CHI MINH',
        'BANGKOK', 'PORT KLANG', 'VIETNAM', 'INDONESIA', 'PHILIPPINES',
        'MALAYSIA', 'THAILAND', 'HAIPHONG', 'VUNG ANG', 'VUNG TAU',
        'CEBU', 'BATANGAS',
    ],
    'SOUTH_ASIA': [
        'INDIA', 'MUMBAI', 'CHENNAI', 'KANDLA', 'VIZAG', 'HALDIA',
        'PARADIP', 'GANGAVARAM', 'KRISHNAPATNAM', 'BANGLADESH',
        'CHITTAGONG', 'MONGLA', 'SRI LANKA', 'COLOMBO', 'PAKISTAN',
        'KARACHI', 'TUTICORIN', 'MUNDRA', 'DHAMRA', 'KAKINADA',
    ],
    'MIDDLE_EAST': [
        'UAE', 'DUBAI', 'FUJAIRAH', 'JEBEL ALI', 'SAUDI', 'JEDDAH',
        'DAMMAM', 'BAHRAIN', 'QATAR', 'OMAN', 'MUSCAT', 'SOHAR',
        'KUWAIT', 'IRAN', 'BANDAR ABBAS', 'RAS AL KHAIMAH',
    ],
    'EUROPE': [
        'AMSTERDAM', 'ROTTERDAM', 'ANTWERP', 'HAMBURG', 'LONDON',
        'IMMINGHAM', 'DUNKIRK', 'GHENT', 'CONSTANTA', 'ISTANBUL',
        'ITALY', 'SPAIN', 'FRANCE', 'GERMANY', 'UK', 'TURKEY',
        'GREECE', 'PIRAEUS', 'RAVENNA', 'GENOA', 'MARSEILLE',
    ],
    'AFRICA': [
        'DURBAN', 'RICHARDS BAY', 'CAPE TOWN', 'MOMBASA',
        'DAR ES SALAAM', 'LAGOS', 'TEMA', 'BEJAIA', 'ORAN',
        'EGYPT', 'ALGERIA', 'MOROCCO', 'SOUTH AFRICA', 'MAPUTO',
    ],
    'AMERICAS': [
        'HOUSTON', 'NEW ORLEANS', 'SANTOS', 'PARANAGUA', 'TUBARAO',
        'VANCOUVER', 'BRAZIL', 'USA', 'ARGENTINA', 'CHILE', 'COLOMBIA',
        'MEXICO', 'EC CANADA', 'USEC', 'USGULF', 'WCSA', 'ECSA',
        'ITAQUI', 'SAO LUIS',
    ],
}


def _get_region(port_name: str) -> str:
    """Get the region for a port name. Returns None if not found."""
    if not port_name:
        return None
    port_upper = port_name.upper().strip()
    for region, ports in REGIONS.items():
        for port in ports:
            if port in port_upper or port_upper in port:
                return region
    return None


def _parse_date_rough(date_str: str):
    """
    Attempt to parse a rough date string to a datetime.
    Shipping dates are often like '2ND JUNE', 'MID JUNE', '01-15 JUNE'.
    Returns a datetime or None.
    """
    if not date_str:
        return None

    from dateutil import parser as dateutil_parser
    import re

    # Clean the date string
    cleaned = date_str.strip().upper()
    # Remove ordinal suffixes
    cleaned = re.sub(r'(\d+)(ST|ND|RD|TH)', r'\1', cleaned)
    # Remove prefixes like 'MID', 'END', 'EARLY', 'BEG'
    cleaned = re.sub(r'^(MID|END|EARLY|BEG|BEGINNING)\s*', '', cleaned)
    # If it's a range like '01-15 JUNE', take the first date
    range_match = re.match(r'(\d{1,2})\s*[-/]\s*\d{1,2}\s+(.*)', cleaned)
    if range_match:
        cleaned = f"{range_match.group(1)} {range_match.group(2)}"

    try:
        return dateutil_parser.parse(cleaned, fuzzy=True, dayfirst=True)
    except (ValueError, TypeError):
        return None


def _date_proximity_score(vessel_date_str: str, cargo_date_str: str) -> float:
    """Calculate date proximity score (0-30)."""
    vessel_date = _parse_date_rough(vessel_date_str)
    cargo_date = _parse_date_rough(cargo_date_str)

    if not vessel_date or not cargo_date:
        # If we can't parse dates, give partial credit
        return 15.0

    diff_days = abs((vessel_date - cargo_date).days)
    if diff_days <= 3:
        return 30.0
    elif diff_days <= 7:
        return 20.0
    elif diff_days <= 14:
        return 10.0
    else:
        return 0.0


def _match_vessel_cargo_vc(vessel: Vessel, cargo: CargoVC) -> tuple:
    """
    Calculate match score between a vessel and a VC cargo.
    Returns (score, notes_list).
    """
    score = 0.0
    notes = []

    # Size score (30 points max)
    if vessel.dwt and cargo.quantity:
        if vessel.dwt >= cargo.quantity:
            ratio = cargo.quantity / vessel.dwt
            if ratio >= 0.6:
                score += 30.0
                notes.append(f"Good size fit: {vessel.dwt} DWT vs {cargo.quantity} MT")
            elif ratio >= 0.4:
                score += 20.0
                notes.append(f"Acceptable size: {vessel.dwt} DWT vs {cargo.quantity} MT")
            else:
                score += 10.0
                notes.append(f"Vessel larger than needed: {vessel.dwt} DWT vs {cargo.quantity} MT")
        else:
            notes.append(f"Vessel too small: {vessel.dwt} DWT vs {cargo.quantity} MT")
    elif vessel.dwt or cargo.quantity:
        score += 15.0
        notes.append("Partial size data available")
    else:
        score += 15.0
        notes.append("No size data to compare")

    # Region score (40 points max)
    vessel_region = _get_region(vessel.open_port)
    cargo_region = _get_region(cargo.load_port)
    if vessel_region and cargo_region:
        if vessel_region == cargo_region:
            score += 40.0
            notes.append(f"Same region: {vessel_region}")
        else:
            # Adjacent region bonus
            adjacent = {
                'EAST_ASIA': ['SE_ASIA'],
                'SE_ASIA': ['EAST_ASIA', 'SOUTH_ASIA'],
                'SOUTH_ASIA': ['SE_ASIA', 'MIDDLE_EAST'],
                'MIDDLE_EAST': ['SOUTH_ASIA', 'EUROPE', 'AFRICA'],
                'EUROPE': ['MIDDLE_EAST', 'AFRICA'],
                'AFRICA': ['EUROPE', 'MIDDLE_EAST', 'AMERICAS'],
                'AMERICAS': ['AFRICA'],
            }
            if cargo_region in adjacent.get(vessel_region, []):
                score += 20.0
                notes.append(f"Adjacent regions: {vessel_region} → {cargo_region}")
    elif vessel_region or cargo_region:
        score += 10.0
        notes.append("Partial location data")

    # Date score (30 points max)
    date_score = _date_proximity_score(vessel.open_date, cargo.laycan)
    score += date_score
    if date_score >= 20:
        notes.append("Good date alignment")
    elif date_score >= 10:
        notes.append("Dates within range")

    return score, notes


def _match_vessel_cargo_tc(vessel: Vessel, cargo: CargoTC) -> tuple:
    """
    Calculate match score between a vessel and a TC cargo.
    Returns (score, notes_list).
    """
    score = 0.0
    notes = []

    # Size score - TC usually doesn't have quantity, give default
    score += 20.0
    notes.append("TC match (size not primary factor)")

    # Region score (40 points max)
    vessel_region = _get_region(vessel.open_port)
    cargo_region = _get_region(cargo.delivery_port)
    if vessel_region and cargo_region:
        if vessel_region == cargo_region:
            score += 40.0
            notes.append(f"Same region: {vessel_region}")
        else:
            adjacent = {
                'EAST_ASIA': ['SE_ASIA'],
                'SE_ASIA': ['EAST_ASIA', 'SOUTH_ASIA'],
                'SOUTH_ASIA': ['SE_ASIA', 'MIDDLE_EAST'],
                'MIDDLE_EAST': ['SOUTH_ASIA', 'EUROPE', 'AFRICA'],
                'EUROPE': ['MIDDLE_EAST', 'AFRICA'],
                'AFRICA': ['EUROPE', 'MIDDLE_EAST', 'AMERICAS'],
                'AMERICAS': ['AFRICA'],
            }
            if cargo_region in adjacent.get(vessel_region, []):
                score += 20.0
                notes.append(f"Adjacent regions: {vessel_region} → {cargo_region}")
    elif vessel_region or cargo_region:
        score += 10.0
        notes.append("Partial location data")

    # Date score (30 points max)
    date_score = _date_proximity_score(vessel.open_date, cargo.laycan)
    score += date_score
    if date_score >= 20:
        notes.append("Good date alignment")
    elif date_score >= 10:
        notes.append("Dates within range")

    return score, notes


def run_matching() -> list:
    """
    Run the matching engine.
    Matches vessels from the last 7 days with cargoes from the last 7 days.
    Returns a list of newly created Match objects.
    """
    cutoff = timezone.now() - timedelta(days=7)
    vessels = Vessel.objects.filter(created_at__gte=cutoff)
    cargoes_vc = CargoVC.objects.filter(created_at__gte=cutoff)
    cargoes_tc = CargoTC.objects.filter(created_at__gte=cutoff)

    new_matches = []

    # Match vessels with VC cargoes
    for vessel in vessels:
        for cargo in cargoes_vc:
            # Check for duplicate match
            exists = Match.objects.filter(
                vessel=vessel, cargo_type='VC', cargo_vc=cargo
            ).exists()
            if exists:
                continue

            score, notes = _match_vessel_cargo_vc(vessel, cargo)

            if score >= 40:
                match = Match.objects.create(
                    vessel=vessel,
                    cargo_type='VC',
                    cargo_vc=cargo,
                    score=round(score, 1),
                    notes='; '.join(notes),
                )
                new_matches.append(match)

    # Match vessels with TC cargoes
    for vessel in vessels:
        for cargo in cargoes_tc:
            # Check for duplicate match
            exists = Match.objects.filter(
                vessel=vessel, cargo_type='TC', cargo_tc=cargo
            ).exists()
            if exists:
                continue

            score, notes = _match_vessel_cargo_tc(vessel, cargo)

            if score >= 40:
                match = Match.objects.create(
                    vessel=vessel,
                    cargo_type='TC',
                    cargo_tc=cargo,
                    score=round(score, 1),
                    notes='; '.join(notes),
                )
                new_matches.append(match)

    return new_matches
