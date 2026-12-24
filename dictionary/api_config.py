"""Load the optional Google API key without making it a website startup dependency."""
from importlib import import_module
import os


def load_google_api_key():
    key = os.environ.get('WORDIER_GOOGLE_API_KEY')
    if key:
        return key
    try:
        config = import_module('dictionary.config')
    except ModuleNotFoundError as error:
        if error.name != 'dictionary.config':
            raise
        return ''
    return config.KEY


KEY = load_google_api_key()
