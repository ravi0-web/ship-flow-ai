from django.contrib import admin

from .models import Email, Vessel, CargoVC, CargoTC, Match, IMAPSettings


@admin.register(Email)
class EmailAdmin(admin.ModelAdmin):
    list_display = ('subject', 'sender', 'category', 'received_date', 'processed')
    list_filter = ('category', 'processed')
    search_fields = ('subject', 'sender', 'body')
    ordering = ('-received_date',)


@admin.register(Vessel)
class VesselAdmin(admin.ModelAdmin):
    list_display = ('name', 'dwt', 'open_port', 'open_date', 'vessel_type', 'created_at')
    search_fields = ('name', 'open_port', 'vessel_type')
    list_filter = ('vessel_type',)
    ordering = ('-created_at',)


@admin.register(CargoVC)
class CargoVCAdmin(admin.ModelAdmin):
    list_display = ('cargo_name', 'load_port', 'discharge_port', 'quantity', 'laycan', 'created_at')
    search_fields = ('cargo_name', 'load_port', 'discharge_port')
    ordering = ('-created_at',)


@admin.register(CargoTC)
class CargoTCAdmin(admin.ModelAdmin):
    list_display = ('cargo_name', 'delivery_port', 'redelivery_port', 'duration', 'laycan', 'created_at')
    search_fields = ('cargo_name', 'delivery_port', 'redelivery_port')
    ordering = ('-created_at',)


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ('vessel', 'cargo_type', 'score', 'matched_at')
    list_filter = ('cargo_type',)
    ordering = ('-score', '-matched_at')


@admin.register(IMAPSettings)
class IMAPSettingsAdmin(admin.ModelAdmin):
    list_display = ('host', 'username', 'is_active', 'last_fetch')
