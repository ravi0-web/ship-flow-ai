from django.apps import AppConfig
import os
import sys


class EmailsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'emails'
    verbose_name = 'Shipping Email Automation'

    def ready(self):
        # Start the background email fetching scheduler when serving the web application.
        # Prevent starting during migrations, tests, or management shells to avoid DB locks.
        if 'runserver' in sys.argv:
            if os.environ.get('RUN_MAIN') == 'true':
                from .scheduler import start
                start()
        elif not any(cmd in sys.argv for cmd in ['migrate', 'makemigrations', 'shell', 'test', 'collectstatic', 'createsuperuser']):
            # For production WSGI/ASGI servers (gunicorn, uwsgi, etc.)
            from .scheduler import start
            start()

