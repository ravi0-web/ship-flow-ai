"""
Demo data generator for the shipping email automation system.
Generates realistic shipping emails and processes them through the full pipeline.
"""

import random
import uuid
from datetime import timedelta

from django.utils import timezone

from .classifier import classify_email
from .extractor import extract_tonnage, extract_cargo_vc, extract_cargo_tc
from .matcher import run_matching, REGIONS
from .models import Email, Vessel, CargoVC, CargoTC


# Vessel names pool
VESSEL_NAMES = [
    'SHENG AN HAI', 'TRUE FRIEND', 'SARONIC CHAMPION', 'OCEAN GLORY',
    'PACIFIC STAR', 'GOLDEN VENTURE', 'IRON PRINCE', 'DRAGON SEA',
    'BLUE HORIZON', 'ETERNAL GRACE', 'FORTUNE WIND', 'NOBLE SPIRIT',
    'CRIMSON TIDE', 'SILVER WAVE', 'JADE EMPRESS', 'NORTHERN STAR',
    'CORAL QUEEN', 'ATLAS PIONEER', 'EMERALD SEAS', 'TITAN MARINER',
]

# Cargo types pool
CARGO_NAMES = [
    'COAL', 'IRON ORE', 'GRAIN', 'CEMENT', 'CLINKER', 'SUGAR',
    'STEEL COILS', 'FERTILIZER', 'BAUXITE', 'NICKEL ORE', 'SOYBEAN',
    'WHEAT', 'CORN', 'RICE', 'PETCOKE', 'LIMESTONE', 'GYPSUM',
    'LOGS', 'WOODCHIPS',
]

# Vessel types
VESSEL_TYPES = [
    'SUPRAMAX', 'ULTRAMAX', 'PANAMAX', 'HANDYSIZE', 'HANDYMAX',
    'CAPESIZE', 'KAMSARMAX',
]

# Broker company names
BROKER_NAMES = [
    'Prime Maritime', 'Ocean Brokers International', 'Atlas Shipping Co',
    'Pacific Trade Partners', 'Eastern Bulk Services', 'Maritime Alliance',
    'Dragon Shipping Corp', 'Golden Bridge Maritime', 'Starline Brokers',
    'Neptune Chartering', 'Horizon Ship Brokers', 'Eagle Maritime',
    'Compass Navigation Ltd', 'Trident Shipping', 'Meridian Brokers',
]

# Flatten all ports from REGIONS for random selection
ALL_PORTS = {}
for region, ports in REGIONS.items():
    for port in ports:
        # Skip country names, keep city/port names
        if len(port) > 3 and port not in [
            'CHINA', 'JAPAN', 'KOREA', 'VIETNAM', 'INDONESIA', 'PHILIPPINES',
            'MALAYSIA', 'THAILAND', 'INDIA', 'BANGLADESH', 'PAKISTAN',
            'ITALY', 'SPAIN', 'FRANCE', 'GERMANY', 'UK', 'TURKEY', 'GREECE',
            'EGYPT', 'ALGERIA', 'MOROCCO', 'BRAZIL', 'USA', 'ARGENTINA',
            'CHILE', 'COLOMBIA', 'MEXICO', 'UAE', 'SAUDI', 'QATAR',
            'IRAN', 'OMAN', 'BAHRAIN', 'KUWAIT', 'SRI LANKA', 'SOUTH AFRICA',
        ]:
            ALL_PORTS[port] = region

PORT_LIST = list(ALL_PORTS.keys())

# Month names
MONTHS = [
    'JANUARY', 'FEBRUARY', 'MARCH', 'APRIL', 'MAY', 'JUNE',
    'JULY', 'AUGUST', 'SEPTEMBER', 'OCTOBER', 'NOVEMBER', 'DECEMBER',
]


def _random_date_str(base_date=None) -> str:
    """Generate a random date string within the next 30 days."""
    if not base_date:
        base_date = timezone.now()
    offset = random.randint(1, 30)
    target = base_date + timedelta(days=offset)
    day = target.day
    month = MONTHS[target.month - 1]

    formats = [
        f"{day} {month}",
        f"{day}{_ordinal(day)} {month}",
        f"{day}/{target.month}",
        f"{day}-{target.month}-{target.year}",
        f"{day} {month[:3]}",
    ]
    return random.choice(formats)


def _ordinal(n: int) -> str:
    """Return ordinal suffix for a number."""
    if 11 <= n <= 13:
        return 'TH'
    return {1: 'ST', 2: 'ND', 3: 'RD'}.get(n % 10, 'TH')


def _random_laycan() -> str:
    """Generate a random laycan date range."""
    base = timezone.now()
    start_offset = random.randint(5, 25)
    start = base + timedelta(days=start_offset)
    end = start + timedelta(days=random.randint(3, 7))

    month = MONTHS[start.month - 1]
    if start.month == end.month:
        return f"{start.day}-{end.day} {month}"
    else:
        end_month = MONTHS[end.month - 1]
        return f"{start.day} {month} - {end.day} {end_month}"


def _generate_tonnage_email() -> dict:
    """Generate a realistic tonnage/vessel email."""
    vessel = random.choice(VESSEL_NAMES)
    dwt = random.randint(28, 180) * 1000 + random.randint(0, 999)
    built_year = random.randint(2005, 2023)
    vessel_type = random.choice(VESSEL_TYPES)
    port = random.choice(PORT_LIST)
    open_date = _random_date_str()
    broker = random.choice(BROKER_NAMES)

    templates = [
        # Template 1: Classic tonnage circular
        f"""MV {vessel}
DWT {dwt} BLT {built_year}
OPEN {port}
O/A {open_date}
{vessel_type} / BULK CARRIER

Best regards,
{broker}""",

        # Template 2: More detailed
        f"""PLS NOTE BELOW OPEN TONNAGE:

VESSEL: MV {vessel}
DWT: {dwt} MT ON {random.choice(['SUMMER', 'TROPICAL'])} DRAFT
BUILT: {built_year}
TYPE: {vessel_type} BULK CARRIER
GRT: {random.randint(15000, 50000)}
LOA: {random.randint(170, 292)}M

OPEN: {port}
ETA: {open_date}

OWNERS ARE FLEXIBLE ON RATES.

Regards,
{broker}""",

        # Template 3: Short form
        f"""MV {vessel} - {dwt} DWT - BLT {built_year}
OPEN {port} {open_date}
{vessel_type}

LOOKING FOR PROMPT CARGO.

RGDS,
{broker}""",

        # Template 4: Multiple info
        f"""OPEN TONNAGE:

M/V {vessel}
FLAG: {random.choice(['PANAMA', 'MARSHALL ISLANDS', 'LIBERIA', 'HONG KONG', 'SINGAPORE'])}
DWT: {dwt} MT
BUILT: {built_year} {random.choice(['JAPAN', 'CHINA', 'KOREA'])}
CLASS: {random.choice(['NK', 'BV', 'LR', 'DNV', 'ABS'])}

SPOT {port}
READY {open_date}

{vessel_type} / BULK CARRIER
{random.randint(4, 5)} HO / {random.randint(4, 5)} HA

BEST REGARDS,
{broker}""",
    ]

    body = random.choice(templates)
    subject = random.choice([
        f'OPEN TONNAGE - MV {vessel}',
        f'MV {vessel} - OPEN {port}',
        f'TONNAGE: MV {vessel} {dwt} DWT',
        f'{vessel_type} - MV {vessel} OPEN',
        f'FW: OPEN VESSEL - {vessel}',
    ])

    return {
        'subject': subject,
        'body': body,
        'sender': f'{broker} <{broker.lower().replace(" ", ".")}@shipping.com>',
    }


def _generate_cargo_vc_email() -> dict:
    """Generate a realistic voyage charter cargo email."""
    cargo = random.choice(CARGO_NAMES)
    quantity = random.randint(20, 150) * 1000
    load_port = random.choice(PORT_LIST)
    discharge_port = random.choice(PORT_LIST)
    # Try to pick different port from load
    attempts = 0
    while discharge_port == load_port and attempts < 10:
        discharge_port = random.choice(PORT_LIST)
        attempts += 1
    laycan = _random_laycan()
    broker = random.choice(BROKER_NAMES)

    templates = [
        # Template 1: Standard cargo enquiry
        f"""CARGO ENQUIRY:

CARGO: {cargo}
QUANTITY: ABT {quantity} MT
LOADING: {load_port}
DISCHARGE: {discharge_port}
LAYCAN: {laycan}

PLS ADVISE SUITABLE TONNAGE.

Best regards,
{broker}""",

        # Template 2: Short form
        f"""{cargo} - {quantity} MT
LOAD: {load_port}
DISCH: {discharge_port}
L/C: {laycan}

CHARTERERS HAVE MORE DETAILS ON REQUEST.

RGDS,
{broker}""",

        # Template 3: Detailed
        f"""PLS NOTE BELOW CARGO REQUIREMENT:

COMMODITY: {cargo}
QTY: {quantity} MTS (+/- 10% MOLOO)
LOAD PORT: {load_port}
DISCHARGE PORT: {discharge_port}
LAYCAN: {laycan}
TERMS: {random.choice(['FOB', 'CFR', 'CIF'])}
FREIGHT IDEA: {random.choice(['PLS OFFER BEST', 'COMPETITIVE RATE EXPECTED', 'USD ' + str(random.randint(8, 35))])}

VESSEL REQUIREMENTS:
- {random.choice(['SUPRAMAX', 'ULTRAMAX', 'PANAMAX', 'HANDYSIZE'])} SIZE
- GEARED/GEARLESS
- SINGLE DECKER

Best regards,
{broker}""",

        # Template 4: Simple enquiry
        f"""STEM: {cargo}
ABT {quantity} MT
{load_port} / {discharge_port}
LAYCAN {laycan}

SHIPMENT FOR DIRECT CHARTERERS.

REGARDS,
{broker}""",
    ]

    body = random.choice(templates)
    subject = random.choice([
        f'CARGO: {cargo} - {load_port}/{discharge_port}',
        f'{cargo} {quantity} MT - {load_port}',
        f'FW: CARGO ENQUIRY - {cargo}',
        f'SHIPMENT: {cargo} EX {load_port}',
        f'STEM: {cargo} - LAYCAN {laycan}',
    ])

    return {
        'subject': subject,
        'body': body,
        'sender': f'{broker} <{broker.lower().replace(" ", ".")}@shipping.com>',
    }


def _generate_cargo_tc_email() -> dict:
    """Generate a realistic time charter cargo email."""
    cargo = random.choice(CARGO_NAMES)
    delivery_port = random.choice(PORT_LIST)
    redelivery_port = random.choice(PORT_LIST)
    attempts = 0
    while redelivery_port == delivery_port and attempts < 10:
        redelivery_port = random.choice(PORT_LIST)
        attempts += 1
    duration = random.choice([
        '4-6 MONTHS', '6-8 MONTHS', '3-5 MONTHS', '10-12 MONTHS',
        '1 YEAR +/- 1 MONTH', 'ABT 6 MONTHS', 'MIN 3 / MAX 5 MONTHS',
        '2-3 LADEN LEGS', 'ONE TRIP TC',
    ])
    laycan = _random_laycan()
    broker = random.choice(BROKER_NAMES)

    templates = [
        # Template 1: Standard TC
        f"""TIME CHARTER REQUIREMENT:

DELIVERY: {delivery_port}
REDELIVERY: {redelivery_port}
DURATION: {duration}
LAYCAN: {laycan}
CARGO: {cargo}

CHARTERERS ARE FIRST CLASS.

Best regards,
{broker}""",

        # Template 2: Short TC
        f"""TC ENQUIRY:

DELY: {delivery_port}
REDELY: {redelivery_port}
PERIOD: {duration}
L/C: {laycan}
INTENTION: {cargo}

PLS OFFER SUITABLE VESSEL.

RGDS,
{broker}""",

        # Template 3: Detailed TC
        f"""PLS NOTE BELOW TIME CHARTER REQUIREMENT:

DELIVERY PORT: {delivery_port}
REDELIVERY PORT: {redelivery_port}
DURATION: {duration}
DATES: {laycan}
CARGO INTENTION: {cargo}
VESSEL TYPE: {random.choice(['SUPRAMAX', 'ULTRAMAX', 'PANAMAX'])} SIZE
DWT: MIN {random.randint(40, 60)}K
TRADING LIMITS: WORLDWIDE EXCL {random.choice(['WAR ZONE', 'SANCTIONED AREAS', 'US SANCTIONS'])}

CHARTERERS: DIRECT / FIRST CLASS
HIRE: {random.choice(['PLS OFFER BEST', 'COMPETITIVE RATE NEEDED'])}

Best regards,
{broker}""",

        # Template 4: Trip TC
        f"""TRIP T/C:

DELIVERY {delivery_port}
REDELIVERY {redelivery_port}
ABOUT {duration}
LAYCAN {laycan}
CARGO: {cargo}

ACCOUNT: {random.choice(['DIRECT CHARTERERS', 'FIRST CLASS OPERATORS', 'TOP TIER ACCOUNT'])}

REGARDS,
{broker}""",
    ]

    body = random.choice(templates)
    subject = random.choice([
        f'TC: {delivery_port}/{redelivery_port} - {duration}',
        f'TIME CHARTER REQ - {delivery_port}',
        f'FW: TC REQUIREMENT - {cargo}',
        f'PERIOD: {duration} - DELY {delivery_port}',
        f'T/C ENQUIRY - {delivery_port} DELIVERY',
    ])

    return {
        'subject': subject,
        'body': body,
        'sender': f'{broker} <{broker.lower().replace(" ", ".")}@shipping.com>',
    }


def generate_demo_email() -> Email:
    """
    Generate a single demo email and process it through the pipeline.
    Returns the created Email object.
    """
    # Weighted random: 50% tonnage, 30% VC, 20% TC
    roll = random.random()
    if roll < 0.50:
        data = _generate_tonnage_email()
    elif roll < 0.80:
        data = _generate_cargo_vc_email()
    else:
        data = _generate_cargo_tc_email()

    # Create unique message ID
    message_id = f'<demo-{uuid.uuid4().hex[:12]}@freedomverse.local>'

    # Random received date within last 3 days
    received_date = timezone.now() - timedelta(
        hours=random.randint(0, 72),
        minutes=random.randint(0, 59),
    )

    # Create email record
    email_obj = Email.objects.create(
        message_id=message_id,
        sender=data['sender'],
        subject=data['subject'],
        body=data['body'],
        received_date=received_date,
    )

    # Classify
    category = classify_email(email_obj.subject, email_obj.body)
    email_obj.category = category
    email_obj.processed = True
    email_obj.save()

    # Extract data based on category
    combined_text = email_obj.subject + '\n' + email_obj.body

    if category == 'TONNAGE':
        extracted = extract_tonnage(combined_text)
        if extracted.get('vessel_name'):
            Vessel.objects.create(
                name=extracted['vessel_name'],
                dwt=extracted.get('dwt'),
                open_port=extracted.get('open_port', ''),
                open_date=extracted.get('open_date', ''),
                vessel_type=extracted.get('vessel_type', ''),
                account_name=extracted.get('account_name', ''),
                email=email_obj,
            )

    elif category == 'CARGO_VC':
        extracted = extract_cargo_vc(combined_text)
        CargoVC.objects.create(
            account_name=extracted.get('account_name', ''),
            cargo_name=extracted.get('cargo_name', ''),
            load_port=extracted.get('load_port', ''),
            discharge_port=extracted.get('discharge_port', ''),
            laycan=extracted.get('laycan', ''),
            quantity=extracted.get('quantity'),
            cargo_type=extracted.get('cargo_type', 'VC'),
            email=email_obj,
        )

    elif category == 'CARGO_TC':
        extracted = extract_cargo_tc(combined_text)
        CargoTC.objects.create(
            account_name=extracted.get('account_name', ''),
            cargo_name=extracted.get('cargo_name', ''),
            delivery_port=extracted.get('delivery_port', ''),
            redelivery_port=extracted.get('redelivery_port', ''),
            duration=extracted.get('duration', ''),
            laycan=extracted.get('laycan', ''),
            cargo_type=extracted.get('cargo_type', 'TC'),
            email=email_obj,
        )

    return email_obj


def seed_demo_data(count: int = 15) -> int:
    """
    Seed the database with demo shipping emails.
    Each email goes through the full classify → extract → store pipeline.
    After all emails are generated, the matching engine runs.

    Returns the count of emails generated.
    """
    generated = 0

    for _ in range(count):
        try:
            generate_demo_email()
            generated += 1
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Error generating demo email: {e}")
            continue

    # Run matching after all demo data is generated
    if generated > 0:
        try:
            new_matches = run_matching()
            import logging
            logging.getLogger(__name__).info(
                f"Generated {generated} demo emails, created {len(new_matches)} matches"
            )
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Error running matching: {e}")

    return generated
