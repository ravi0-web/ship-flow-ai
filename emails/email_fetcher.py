"""
IMAP email fetcher.
Connects to configured IMAP server, fetches unseen emails,
processes them through the classification and extraction pipeline.
"""

import email
import imaplib
import logging
from email.header import decode_header
from email.utils import parseaddr, parsedate_to_datetime

from django.utils import timezone

from .classifier import classify_email
from .extractor import extract_tonnage, extract_cargo_vc, extract_cargo_tc
from .matcher import run_matching
from .models import Email, Vessel, CargoVC, CargoTC, IMAPSettings

logger = logging.getLogger(__name__)


def _decode_header_value(value: str) -> str:
    """Decode an email header value that may be encoded."""
    if not value:
        return ''
    decoded_parts = decode_header(value)
    result = []
    for part, encoding in decoded_parts:
        if isinstance(part, bytes):
            result.append(part.decode(encoding or 'utf-8', errors='replace'))
        else:
            result.append(part)
    return ' '.join(result)


def _get_email_body(msg) -> str:
    """Extract the text body from an email message."""
    body = ''
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get('Content-Disposition', ''))
            if content_type == 'text/plain' and 'attachment' not in content_disposition:
                try:
                    charset = part.get_content_charset() or 'utf-8'
                    body = part.get_payload(decode=True).decode(charset, errors='replace')
                    break
                except Exception:
                    pass
            elif content_type == 'text/html' and not body:
                try:
                    charset = part.get_content_charset() or 'utf-8'
                    body = part.get_payload(decode=True).decode(charset, errors='replace')
                except Exception:
                    pass
    else:
        try:
            charset = msg.get_content_charset() or 'utf-8'
            body = msg.get_payload(decode=True).decode(charset, errors='replace')
        except Exception:
            body = str(msg.get_payload())

    return body


def _process_email(email_obj: Email, category: str):
    """
    Process a single email: classify it, extract data, create records.
    """
    email_obj.category = category
    email_obj.processed = True
    email_obj.save()

    combined_text = email_obj.subject + '\n' + email_obj.body

    if category == 'TONNAGE':
        data = extract_tonnage(combined_text)
        if data.get('vessel_name'):
            Vessel.objects.create(
                name=data['vessel_name'],
                dwt=data.get('dwt'),
                open_port=data.get('open_port', ''),
                open_date=data.get('open_date', ''),
                vessel_type=data.get('vessel_type', ''),
                account_name=data.get('account_name', ''),
                email=email_obj,
            )

    elif category == 'CARGO_VC':
        data = extract_cargo_vc(combined_text)
        CargoVC.objects.create(
            account_name=data.get('account_name', ''),
            cargo_name=data.get('cargo_name', ''),
            load_port=data.get('load_port', ''),
            discharge_port=data.get('discharge_port', ''),
            laycan=data.get('laycan', ''),
            quantity=data.get('quantity'),
            cargo_type=data.get('cargo_type', 'VC'),
            email=email_obj,
        )

    elif category == 'CARGO_TC':
        data = extract_cargo_tc(combined_text)
        CargoTC.objects.create(
            account_name=data.get('account_name', ''),
            cargo_name=data.get('cargo_name', ''),
            delivery_port=data.get('delivery_port', ''),
            redelivery_port=data.get('redelivery_port', ''),
            duration=data.get('duration', ''),
            laycan=data.get('laycan', ''),
            cargo_type=data.get('cargo_type', 'TC'),
            email=email_obj,
        )


def fetch_emails() -> int:
    """
    Fetch emails from configured IMAP server.
    Returns count of new emails fetched and processed.
    """
    try:
        settings = IMAPSettings.objects.filter(is_active=True).first()
    except Exception:
        logger.warning("No IMAP settings configured or database not ready")
        return 0

    if not settings:
        logger.info("No active IMAP settings found")
        return 0

    if not settings.username or not settings.password:
        logger.warning("IMAP credentials not configured")
        return 0

    count = 0
    mail = None

    try:
        # Connect to IMAP server
        if settings.use_ssl:
            mail = imaplib.IMAP4_SSL(settings.host, settings.port)
        else:
            mail = imaplib.IMAP4(settings.host, settings.port)

        mail.login(settings.username, settings.password)
        mail.select(settings.folder)

        # Search for unseen emails
        status, messages = mail.search(None, 'UNSEEN')
        if status != 'OK':
            logger.error("Failed to search for emails")
            return 0

        email_ids = messages[0].split()
        logger.info(f"Found {len(email_ids)} unseen emails")

        # Cap the number of fetched emails to the most recent 20 per cycle to avoid overloading
        MAX_EMAILS_PER_FETCH = 20
        if len(email_ids) > MAX_EMAILS_PER_FETCH:
            logger.info(f"Capping fetch to the {MAX_EMAILS_PER_FETCH} most recent unseen emails")
            email_ids = email_ids[-MAX_EMAILS_PER_FETCH:]

        for eid in email_ids:
            try:
                status, msg_data = mail.fetch(eid, '(RFC822)')
                if status != 'OK':
                    continue

                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)

                # Extract headers
                message_id = msg.get('Message-ID', f'generated-{eid.decode()}-{timezone.now().timestamp()}')
                message_id = message_id.strip()

                # Skip if already in DB
                if Email.objects.filter(message_id=message_id).exists():
                    continue

                subject = _decode_header_value(msg.get('Subject', ''))
                sender_name, sender_email = parseaddr(msg.get('From', ''))
                sender = _decode_header_value(sender_name) or sender_email
                body = _get_email_body(msg)

                # Classify the email before saving to database.
                # Discard non-shipping emails (classified as 'UNKNOWN') to keep DB clean.
                category = classify_email(subject, body)
                if category == 'UNKNOWN':
                    continue

                # Parse date
                received_date = None
                date_str = msg.get('Date')
                if date_str:
                    try:
                        received_date = parsedate_to_datetime(date_str)
                        if received_date and not timezone.is_aware(received_date):
                            received_date = timezone.make_aware(received_date)
                    except Exception:
                        received_date = timezone.now()
                else:
                    received_date = timezone.now()

                # Create email record for shipping emails
                email_obj = Email.objects.create(
                    message_id=message_id,
                    sender=sender,
                    subject=subject,
                    body=body,
                    received_date=received_date,
                )

                # Process the email
                _process_email(email_obj, category)
                count += 1

            except Exception as e:
                logger.error(f"Error processing email {eid}: {e}")
                continue

        # Update last fetch timestamp
        settings.last_fetch = timezone.now()
        settings.save()

        # Run matching after processing all emails
        if count > 0:
            new_matches = run_matching()
            logger.info(f"Created {len(new_matches)} new matches")

    except imaplib.IMAP4.error as e:
        logger.error(f"IMAP error: {e}")
        raise
    except Exception as e:
        logger.error(f"Error fetching emails: {e}")
        raise
    finally:
        if mail:
            try:
                mail.close()
                mail.logout()
            except Exception:
                pass

    return count
