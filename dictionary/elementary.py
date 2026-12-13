"""Single source for the existing Elementary words and example sentences."""

import json
from functools import lru_cache
from pathlib import Path


CATALOG_PATH = Path(__file__).parent / 'data' / 'elementary_words.json'


def elementary_catalog_version():
    metadata = CATALOG_PATH.stat()
    return metadata.st_mtime_ns, metadata.st_size


# Preserve these dictionary objects: legacy views import references to them.
fh_word_dict = {}
fh_dict = {}
fh_word_dict1 = {}


def _refresh_lookup(target, source):
    target.update(source)
    for key in list(target):
        if key not in source:
            del target[key]


@lru_cache(maxsize=1)
def _load_elementary_catalog(version):
    with CATALOG_PATH.open(encoding='utf-8') as catalog_file:
        catalog = json.load(catalog_file)
    words = catalog['words']
    _refresh_lookup(fh_word_dict, {str(entry['id']): entry['word'] for entry in words})
    _refresh_lookup(fh_dict, {
        **{entry['word']: entry['sentence'] for entry in words},
        **catalog['additional_sentences'],
    })
    _refresh_lookup(fh_word_dict1, {
        str(entry['scramble_order']): entry['word']
        for entry in words if 'scramble_order' in entry
    })
    return catalog


def get_elementary_catalog():
    return _load_elementary_catalog(elementary_catalog_version())


get_elementary_catalog()
