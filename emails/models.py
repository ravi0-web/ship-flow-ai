from django.db import models


class Email(models.Model):
    """Incoming shipping email record."""

    CATEGORY_CHOICES = [
        ('TONNAGE', 'Tonnage'),
        ('CARGO_VC', 'Cargo Voyage Charter'),
        ('CARGO_TC', 'Cargo Time Charter'),
        ('UNKNOWN', 'Unknown'),
    ]

    message_id = models.CharField(max_length=512, unique=True, db_index=True,
                                  help_text="Unique Message-ID header for deduplication")
    sender = models.CharField(max_length=255, blank=True, default='')
    subject = models.CharField(max_length=512, blank=True, default='')
    body = models.TextField(blank=True, default='')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='UNKNOWN')
    received_date = models.DateTimeField(null=True, blank=True)
    processed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-received_date']

    def __str__(self):
        return f"[{self.category}] {self.subject[:60]}"


class Vessel(models.Model):
    """Extracted vessel/tonnage information from emails."""

    name = models.CharField(max_length=100)
    dwt = models.IntegerField(null=True, blank=True, help_text="Deadweight tonnage")
    open_port = models.CharField(max_length=100, blank=True, default='')
    open_date = models.CharField(max_length=100, blank=True, default='')
    vessel_type = models.CharField(max_length=50, blank=True, default='')
    account_name = models.CharField(max_length=200, blank=True, default='')
    email = models.ForeignKey(Email, on_delete=models.CASCADE, related_name='vessels')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.dwt or '?'} DWT)"


class CargoVC(models.Model):
    """Extracted voyage charter cargo information."""

    account_name = models.CharField(max_length=200, blank=True, default='')
    cargo_name = models.CharField(max_length=100, blank=True, default='')
    load_port = models.CharField(max_length=100, blank=True, default='')
    discharge_port = models.CharField(max_length=100, blank=True, default='')
    laycan = models.CharField(max_length=100, blank=True, default='')
    quantity = models.IntegerField(null=True, blank=True, help_text="Quantity in MT")
    cargo_type = models.CharField(max_length=50, blank=True, default='')
    email = models.ForeignKey(Email, on_delete=models.CASCADE, related_name='cargo_vcs')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Cargo (Voyage Charter)"
        verbose_name_plural = "Cargoes (Voyage Charter)"

    def __str__(self):
        return f"{self.cargo_name} | {self.load_port} → {self.discharge_port}"


class CargoTC(models.Model):
    """Extracted time charter cargo information."""

    account_name = models.CharField(max_length=200, blank=True, default='')
    cargo_name = models.CharField(max_length=100, blank=True, default='')
    delivery_port = models.CharField(max_length=100, blank=True, default='')
    redelivery_port = models.CharField(max_length=100, blank=True, default='')
    duration = models.CharField(max_length=100, blank=True, default='')
    laycan = models.CharField(max_length=100, blank=True, default='')
    cargo_type = models.CharField(max_length=50, blank=True, default='')
    email = models.ForeignKey(Email, on_delete=models.CASCADE, related_name='cargo_tcs')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Cargo (Time Charter)"
        verbose_name_plural = "Cargoes (Time Charter)"

    def __str__(self):
        return f"{self.cargo_name} | {self.delivery_port} → {self.redelivery_port}"


class Match(models.Model):
    """Vessel-cargo match result."""

    CARGO_TYPE_CHOICES = [
        ('VC', 'Voyage Charter'),
        ('TC', 'Time Charter'),
    ]

    vessel = models.ForeignKey(Vessel, on_delete=models.CASCADE, related_name='matches')
    cargo_type = models.CharField(max_length=5, choices=CARGO_TYPE_CHOICES)
    cargo_vc = models.ForeignKey(CargoVC, on_delete=models.CASCADE, null=True, blank=True,
                                 related_name='matches')
    cargo_tc = models.ForeignKey(CargoTC, on_delete=models.CASCADE, null=True, blank=True,
                                 related_name='matches')
    score = models.FloatField(default=0.0, help_text="Match score 0-100")
    notes = models.TextField(blank=True, default='')
    matched_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-score', '-matched_at']

    def __str__(self):
        cargo_name = ''
        if self.cargo_vc:
            cargo_name = self.cargo_vc.cargo_name
        elif self.cargo_tc:
            cargo_name = self.cargo_tc.cargo_name
        return f"{self.vessel.name} ↔ {cargo_name} (Score: {self.score})"


class IMAPSettings(models.Model):
    """IMAP email server configuration."""

    host = models.CharField(max_length=255, default='imap.gmail.com')
    port = models.IntegerField(default=993)
    username = models.CharField(max_length=255, blank=True, default='')
    password = models.CharField(max_length=255, blank=True, default='',
                                help_text="Encrypted password / app password")
    use_ssl = models.BooleanField(default=True)
    folder = models.CharField(max_length=100, default='INBOX')
    is_active = models.BooleanField(default=False)
    last_fetch = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "IMAP Settings"
        verbose_name_plural = "IMAP Settings"

    def __str__(self):
        return f"{self.username}@{self.host} ({'active' if self.is_active else 'inactive'})"
