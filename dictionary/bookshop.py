"""The public book catalogue. Purchases and downloads are handled by Payhip."""
import json
from functools import lru_cache
from pathlib import Path

from django.shortcuts import render


@lru_cache(maxsize=1)
def get_catalog():
    with (Path(__file__).parent / 'data' / 'bookshop.json').open(encoding='utf-8') as source:
        catalog = json.load(source)
    groups = {collection['slug']: collection for collection in catalog['collections']}
    for book in catalog['books']:
        book['category'] = groups[book['collection']]['short_title']
    for collection in catalog['collections']:
        collection['books'] = [book for book in catalog['books'] if book['collection'] == collection['slug']]
    return catalog


def bookshop(request):
    return render(request, 'bookshop.html', get_catalog())