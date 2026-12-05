"""Starts the ISU Course Ratings website.

    python main.py

The first run installs Django if it's missing, sets up the database (loading the course
catalog from course_data.csv) and creates a demo admin account. Then it starts the site
and opens it in your browser. Press Ctrl+C to stop.

Demo admin: admin / AdminPass99   (set APP_ADMIN_PASSWORD to choose another password)
"""
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DJANGO_DIR = ROOT / "course_ratings"
ADDRESS = "127.0.0.1:8000"
URL = f"http://{ADDRESS}/browse/"


def ensureDjango():
    try:
        import django  # noqa: F401
    except ImportError:
        print("Installing Django (first run only)...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q",
                               "-r", str(DJANGO_DIR / "requirements.txt")])


def setupDjango():
    sys.path.insert(0, str(DJANGO_DIR))
    os.chdir(DJANGO_DIR)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "course_ratings.settings")
    import django
    django.setup()


def createAdmin():
    from django.contrib.auth.models import User
    if not User.objects.filter(username="admin").exists():
        User.objects.create_superuser("admin", "admin@ilstu.edu",
                                      os.environ.get("APP_ADMIN_PASSWORD", "AdminPass99"))
        print("Created the demo admin account: admin / AdminPass99")


def main():
    if sys.version_info < (3, 10):
        sys.exit("Please use Python 3.10 or newer.")
    ensureDjango()
    setupDjango()
    from django.core.management import call_command
    print("Setting up the database...")
    call_command("migrate", verbosity=0)
    createAdmin()
    if "--no-browser" not in sys.argv:
        threading.Thread(target=lambda: (time.sleep(2), webbrowser.open(URL)), daemon=True).start()
    print(f"\nISU Course Ratings is running at {URL}  (press Ctrl+C to stop)\n")
    call_command("runserver", ADDRESS, use_reloader=False)


if __name__ == "__main__":
    main()
