"""Copy to config.py for local use. Keep private values out of Git."""
import os

KEY = os.environ.get('WORDIER_GOOGLE_API_KEY', '')
