"""
Django views for the Shipping Email Automation API.
All views return JsonResponse and use @csrf_exempt for API simplicity.
"""

import json
import logging
from datetime import timedelta

from django.core.paginator import Paginator
from django.db.models import Q, Count
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import Email, Vessel, CargoVC, CargoTC, Match, IMAPSettings

logger = logging.getLogger(__name__)

ITEMS_PER_PAGE = 20


def _serialize_email(email_obj):
    """Serialize an Email object to dict."""
    return {
        'id': email_obj.id,
        'message_id': email_obj.message_id,
        'sender': email_obj.sender,
        'subject': email_obj.subject,
        'body': email_obj.body[:500],
        'category': email_obj.category,
        'received_date': email_obj.received_date.isoformat() if email_obj.received_date else None,
        'processed': email_obj.processed,
        'created_at': email_obj.created_at.isoformat(),
    }


def _serialize_vessel(vessel):
    """Serialize a Vessel object to dict."""
    return {
        'id': vessel.id,
        'name': vessel.name,
        'dwt': vessel.dwt,
        'open_port': vessel.open_port,
        'open_date': vessel.open_date,
        'vessel_type': vessel.vessel_type,
        'account_name': vessel.account_name,
        'email_id': vessel.email_id,
        'email_subject': vessel.email.subject if vessel.email else '',
        'created_at': vessel.created_at.isoformat(),
    }


def _serialize_cargo_vc(cargo):
    """Serialize a CargoVC object to dict."""
    return {
        'id': cargo.id,
        'type': 'VC',
        'account_name': cargo.account_name,
        'cargo_name': cargo.cargo_name,
        'load_port': cargo.load_port,
        'discharge_port': cargo.discharge_port,
        'laycan': cargo.laycan,
        'quantity': cargo.quantity,
        'cargo_type': cargo.cargo_type,
        'email_id': cargo.email_id,
        'email_subject': cargo.email.subject if cargo.email else '',
        'created_at': cargo.created_at.isoformat(),
    }


def _serialize_cargo_tc(cargo):
    """Serialize a CargoTC object to dict."""
    return {
        'id': cargo.id,
        'type': 'TC',
        'account_name': cargo.account_name,
        'cargo_name': cargo.cargo_name,
        'delivery_port': cargo.delivery_port,
        'redelivery_port': cargo.redelivery_port,
        'duration': cargo.duration,
        'laycan': cargo.laycan,
        'cargo_type': cargo.cargo_type,
        'email_id': cargo.email_id,
        'email_subject': cargo.email.subject if cargo.email else '',
        'created_at': cargo.created_at.isoformat(),
    }


def _serialize_match(match):
    """Serialize a Match object to dict."""
    data = {
        'id': match.id,
        'vessel_name': match.vessel.name if match.vessel else '',
        'vessel_dwt': match.vessel.dwt if match.vessel else None,
        'vessel_open_port': match.vessel.open_port if match.vessel else '',
        'cargo_type': match.cargo_type,
        'score': match.score,
        'notes': match.notes,
        'matched_at': match.matched_at.isoformat(),
    }

    if match.cargo_type == 'VC' and match.cargo_vc:
        data['cargo_name'] = match.cargo_vc.cargo_name
        data['cargo_port'] = f"{match.cargo_vc.load_port} → {match.cargo_vc.discharge_port}"
        data['cargo_quantity'] = match.cargo_vc.quantity
        data['cargo_laycan'] = match.cargo_vc.laycan
    elif match.cargo_type == 'TC' and match.cargo_tc:
        data['cargo_name'] = match.cargo_tc.cargo_name
        data['cargo_port'] = f"{match.cargo_tc.delivery_port} → {match.cargo_tc.redelivery_port}"
        data['cargo_quantity'] = None
        data['cargo_laycan'] = match.cargo_tc.laycan
        data['cargo_duration'] = match.cargo_tc.duration
    else:
        data['cargo_name'] = ''
        data['cargo_port'] = ''
        data['cargo_quantity'] = None
        data['cargo_laycan'] = ''

    return data


@csrf_exempt
@require_http_methods(["GET"])
def dashboard(request):
    """
    GET /api/dashboard/
    Returns dashboard summary statistics.
    """
    try:
        today = timezone.now().date()
        today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)

        total_emails = Email.objects.count()
        tonnage_count = Email.objects.filter(category='TONNAGE').count()
        cargo_vc_count = Email.objects.filter(category='CARGO_VC').count()
        cargo_tc_count = Email.objects.filter(category='CARGO_TC').count()
        unknown_count = Email.objects.filter(category='UNKNOWN').count()
        match_count = Match.objects.count()
        today_emails = Email.objects.filter(received_date__gte=today_start).count()
        vessel_count = Vessel.objects.count()

        # Recent emails (last 5)
        recent_emails = [
            _serialize_email(e)
            for e in Email.objects.all()[:5]
        ]

        # Recent matches (last 5)
        recent_matches = [
            _serialize_match(m)
            for m in Match.objects.select_related(
                'vessel', 'cargo_vc', 'cargo_tc'
            ).all()[:5]
        ]

        return JsonResponse({
            'status': 'success',
            'data': {
                'total_emails': total_emails,
                'tonnage_count': tonnage_count,
                'cargo_vc_count': cargo_vc_count,
                'cargo_tc_count': cargo_tc_count,
                'unknown_count': unknown_count,
                'match_count': match_count,
                'today_emails': today_emails,
                'vessel_count': vessel_count,
                'recent_emails': recent_emails,
                'recent_matches': recent_matches,
            }
        })
    except Exception as e:
        logger.error(f"Dashboard error: {e}")
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def email_list(request):
    """
    GET /api/emails/?category=&search=&page=
    Paginated email list with optional filters.
    """
    try:
        category = request.GET.get('category', '').strip()
        search = request.GET.get('search', '').strip()
        page_num = request.GET.get('page', 1)

        queryset = Email.objects.all()

        if category and category != 'ALL':
            queryset = queryset.filter(category=category)

        if search:
            queryset = queryset.filter(
                Q(subject__icontains=search) |
                Q(sender__icontains=search) |
                Q(body__icontains=search)
            )

        paginator = Paginator(queryset, ITEMS_PER_PAGE)
        page = paginator.get_page(page_num)

        emails = [_serialize_email(e) for e in page.object_list]

        return JsonResponse({
            'status': 'success',
            'data': {
                'emails': emails,
                'total': paginator.count,
                'page': page.number,
                'total_pages': paginator.num_pages,
                'has_next': page.has_next(),
                'has_prev': page.has_previous(),
            }
        })
    except Exception as e:
        logger.error(f"Email list error: {e}")
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def vessel_list(request):
    """
    GET /api/vessels/?search=&page=
    Paginated vessel list with optional search.
    """
    try:
        search = request.GET.get('search', '').strip()
        page_num = request.GET.get('page', 1)

        queryset = Vessel.objects.select_related('email').all()

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(open_port__icontains=search) |
                Q(vessel_type__icontains=search) |
                Q(account_name__icontains=search)
            )

        paginator = Paginator(queryset, ITEMS_PER_PAGE)
        page = paginator.get_page(page_num)

        vessels = [_serialize_vessel(v) for v in page.object_list]

        return JsonResponse({
            'status': 'success',
            'data': {
                'vessels': vessels,
                'total': paginator.count,
                'page': page.number,
                'total_pages': paginator.num_pages,
                'has_next': page.has_next(),
                'has_prev': page.has_previous(),
            }
        })
    except Exception as e:
        logger.error(f"Vessel list error: {e}")
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def cargo_list(request):
    """
    GET /api/cargoes/?type=vc|tc&search=&page=
    Combined cargo list (both VC and TC).
    """
    try:
        cargo_type = request.GET.get('type', '').strip().upper()
        search = request.GET.get('search', '').strip()
        page_num = int(request.GET.get('page', 1))

        results = []

        # Get VC cargoes
        if cargo_type != 'TC':
            vc_qs = CargoVC.objects.select_related('email').all()
            if search:
                vc_qs = vc_qs.filter(
                    Q(cargo_name__icontains=search) |
                    Q(load_port__icontains=search) |
                    Q(discharge_port__icontains=search) |
                    Q(account_name__icontains=search)
                )
            results.extend([_serialize_cargo_vc(c) for c in vc_qs])

        # Get TC cargoes
        if cargo_type != 'VC':
            tc_qs = CargoTC.objects.select_related('email').all()
            if search:
                tc_qs = tc_qs.filter(
                    Q(cargo_name__icontains=search) |
                    Q(delivery_port__icontains=search) |
                    Q(redelivery_port__icontains=search) |
                    Q(account_name__icontains=search)
                )
            results.extend([_serialize_cargo_tc(c) for c in tc_qs])

        # Sort by created_at descending
        results.sort(key=lambda x: x['created_at'], reverse=True)

        # Manual pagination
        total = len(results)
        start = (page_num - 1) * ITEMS_PER_PAGE
        end = start + ITEMS_PER_PAGE
        page_results = results[start:end]
        total_pages = (total + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE if total > 0 else 1

        return JsonResponse({
            'status': 'success',
            'data': {
                'cargoes': page_results,
                'total': total,
                'page': page_num,
                'total_pages': total_pages,
                'has_next': page_num < total_pages,
                'has_prev': page_num > 1,
            }
        })
    except Exception as e:
        logger.error(f"Cargo list error: {e}")
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def match_list(request):
    """
    GET /api/matches/?page=
    Match list with vessel and cargo details.
    """
    try:
        page_num = request.GET.get('page', 1)

        queryset = Match.objects.select_related(
            'vessel', 'cargo_vc', 'cargo_tc'
        ).all()

        paginator = Paginator(queryset, ITEMS_PER_PAGE)
        page = paginator.get_page(page_num)

        matches = [_serialize_match(m) for m in page.object_list]

        return JsonResponse({
            'status': 'success',
            'data': {
                'matches': matches,
                'total': paginator.count,
                'page': page.number,
                'total_pages': paginator.num_pages,
                'has_next': page.has_next(),
                'has_prev': page.has_previous(),
            }
        })
    except Exception as e:
        logger.error(f"Match list error: {e}")
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def settings_view(request):
    """
    GET /api/settings/ - Return current IMAP settings (password masked)
    POST /api/settings/ - Save IMAP settings
    """
    try:
        if request.method == 'GET':
            settings = IMAPSettings.objects.first()
            total_emails = Email.objects.count()
            total_vessels = Vessel.objects.count()
            if not settings:
                return JsonResponse({
                    'status': 'success',
                    'data': {
                        'host': 'imap.gmail.com',
                        'port': 993,
                        'username': '',
                        'password': '',
                        'use_ssl': True,
                        'folder': 'INBOX',
                        'is_active': False,
                        'last_fetch': None,
                        'total_emails': total_emails,
                        'total_vessels': total_vessels,
                    }
                })

            return JsonResponse({
                'status': 'success',
                'data': {
                    'host': settings.host,
                    'port': settings.port,
                    'username': settings.username,
                    'password': '••••••••' if settings.password else '',
                    'use_ssl': settings.use_ssl,
                    'folder': settings.folder,
                    'is_active': settings.is_active,
                    'last_fetch': settings.last_fetch.isoformat() if settings.last_fetch else None,
                    'total_emails': total_emails,
                    'total_vessels': total_vessels,
                }
            })

        else:  # POST
            try:
                data = json.loads(request.body)
            except json.JSONDecodeError:
                return JsonResponse(
                    {'status': 'error', 'message': 'Invalid JSON'},
                    status=400
                )

            settings, created = IMAPSettings.objects.get_or_create(
                pk=1,
                defaults={
                    'host': data.get('host', 'imap.gmail.com'),
                    'port': data.get('port', 993),
                    'username': data.get('username', ''),
                    'password': data.get('password', ''),
                    'use_ssl': data.get('use_ssl', True),
                    'folder': data.get('folder', 'INBOX'),
                    'is_active': data.get('is_active', False),
                }
            )

            if not created:
                settings.host = data.get('host', settings.host)
                settings.port = data.get('port', settings.port)
                settings.username = data.get('username', settings.username)
                # Only update password if a new one is provided (not the masked placeholder)
                new_password = data.get('password', '')
                if new_password and new_password != '••••••••':
                    settings.password = new_password
                settings.use_ssl = data.get('use_ssl', settings.use_ssl)
                settings.folder = data.get('folder', settings.folder)
                settings.is_active = data.get('is_active', settings.is_active)
                settings.save()

            return JsonResponse({
                'status': 'success',
                'message': 'Settings saved successfully',
            })

    except Exception as e:
        logger.error(f"Settings error: {e}")
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def trigger_fetch(request):
    """
    POST /api/fetch-emails/
    Manually trigger email fetch from IMAP server.
    """
    try:
        from .email_fetcher import fetch_emails
        count = fetch_emails()
        return JsonResponse({
            'status': 'success',
            'message': f'Fetched and processed {count} new emails',
            'count': count,
        })
    except Exception as e:
        logger.error(f"Fetch error: {e}")
        return JsonResponse({
            'status': 'error',
            'message': f'Error fetching emails: {str(e)}',
        })


@csrf_exempt
@require_http_methods(["POST"])
def generate_demo(request):
    """
    POST /api/demo/generate/
    Generate demo shipping emails.
    """
    try:
        try:
            data = json.loads(request.body) if request.body else {}
        except json.JSONDecodeError:
            data = {}

        count = int(data.get('count', 15))
        count = min(count, 100)  # Cap at 100

        from .demo_data import seed_demo_data
        generated = seed_demo_data(count=count)

        return JsonResponse({
            'status': 'success',
            'message': f'Generated {generated} demo emails',
            'count': generated,
        })
    except Exception as e:
        logger.error(f"Demo generation error: {e}")
        return JsonResponse({
            'status': 'error',
            'message': f'Error generating demo data: {str(e)}',
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def clear_data(request):
    """
    POST /api/demo/clear/
    Clear all email, vessel, cargo, and match data.
    """
    try:
        match_count = Match.objects.count()
        vessel_count = Vessel.objects.count()
        cargo_vc_count = CargoVC.objects.count()
        cargo_tc_count = CargoTC.objects.count()
        email_count = Email.objects.count()

        Match.objects.all().delete()
        Vessel.objects.all().delete()
        CargoVC.objects.all().delete()
        CargoTC.objects.all().delete()
        Email.objects.all().delete()

        return JsonResponse({
            'status': 'success',
            'message': (
                f'Cleared {email_count} emails, {vessel_count} vessels, '
                f'{cargo_vc_count} VC cargoes, {cargo_tc_count} TC cargoes, '
                f'{match_count} matches'
            ),
        })
    except Exception as e:
        logger.error(f"Clear data error: {e}")
        return JsonResponse({
            'status': 'error',
            'message': f'Error clearing data: {str(e)}',
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def chart_data(request):
    """
    GET /api/stats/chart/
    Return email counts by category for the last 7 days (for charting).
    """
    try:
        today = timezone.now().date()
        days = []

        for i in range(6, -1, -1):
            day = today - timedelta(days=i)
            day_start = timezone.now().replace(
                year=day.year, month=day.month, day=day.day,
                hour=0, minute=0, second=0, microsecond=0
            )
            day_end = day_start + timedelta(days=1)

            day_emails = Email.objects.filter(
                received_date__gte=day_start,
                received_date__lt=day_end
            )

            days.append({
                'date': day.isoformat(),
                'label': day.strftime('%b %d'),
                'tonnage': day_emails.filter(category='TONNAGE').count(),
                'cargo_vc': day_emails.filter(category='CARGO_VC').count(),
                'cargo_tc': day_emails.filter(category='CARGO_TC').count(),
                'unknown': day_emails.filter(category='UNKNOWN').count(),
                'total': day_emails.count(),
            })

        return JsonResponse({
            'status': 'success',
            'data': {
                'days': days,
            }
        })
    except Exception as e:
        logger.error(f"Chart data error: {e}")
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)
