"""
URL patterns for the emails API.
"""

from django.urls import path

from . import views

app_name = 'emails'

urlpatterns = [
    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # Email management
    path('emails/', views.email_list, name='email-list'),

    # Vessels
    path('vessels/', views.vessel_list, name='vessel-list'),

    # Cargoes (VC + TC)
    path('cargoes/', views.cargo_list, name='cargo-list'),

    # Matches
    path('matches/', views.match_list, name='match-list'),

    # IMAP Settings
    path('settings/', views.settings_view, name='settings'),

    # Email fetch trigger
    path('fetch-emails/', views.trigger_fetch, name='fetch-emails'),

    # Demo data
    path('demo/generate/', views.generate_demo, name='demo-generate'),
    path('demo/clear/', views.clear_data, name='demo-clear'),

    # Chart data
    path('stats/chart/', views.chart_data, name='chart-data'),
]
