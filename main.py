import os
import sys
import webview
import django
from django.core.management import call_command
from threading import Thread

# Initialize Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

def run_server():
    # Automatically apply migrations on startup
    try:
        print("Checking database migrations...")
        call_command('migrate', interactive=False)
    except Exception as e:
        print(f"Migration error: {e}")
        
    from django.core.servers.basehttp import get_internal_wsgi_application
    from werkzeug.serving import run_simple
    
    app = get_internal_wsgi_application()
    run_simple('127.0.0.1', 8000, app, use_reloader=False)

if __name__ == '__main__':
    # Start Django in a background thread
    t = Thread(target=run_server)
    t.daemon = True
    t.start()

    # Launch the Desktop Window
    webview.create_window(
        'Quick Save Mart POS', 
        'http://127.0.0.1:8000',
        width=1200,
        height=800,
        resizable=True
    )
    webview.start()