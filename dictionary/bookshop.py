"""The public book catalogue. Purchases and downloads are handled by Payhip."""
import json
from functools import lru_cache
from pathlib import Path

from django.shortcuts import render
from django.urls import reverse


CATALOG_SOURCES = {
    'leo-ivy': {
        'filename': 'bookshop.json',
        'title': 'Leo & Ivy',
        'description': 'Twenty connected adventures for curious early readers aged 5–6.',
        'route_name': 'bookshop_leo_ivy',
    },
    'originals': {
        'filename': 'bookshop_originals.json',
        'title': 'Original Wordier Books',
        'description': 'Twenty-five gentle stories about feelings, friendship, nature and growing brave.',
        'route_name': 'bookshop_originals',
    },
}


PAGE_CONTENT = {
    'main': {
        'page_title': 'Children’s Digital Storybook Shop | Wordier',
        'meta_description': 'Explore 45 illustrated digital PDF storybooks and nine five-book collections for children aged 3–6. Individual eBooks are $3.99, or choose five for $15.',
        'og_title': 'Forty-five little adventures | Wordier Bookshop',
        'og_description': 'Original Wordier favourites join the Leo and Ivy series in one illustrated digital storybook shop.',
        'og_image': 'bookshop/ivy-wonder-club-books-01-05.jpg',
        'canonical_path': '/bookshop/',
        'hero_eyebrow': 'Forty-five stories. Nine lovely collections.',
        'hero_line_one': 'Every feeling.',
        'hero_line_two': 'Every question.',
        'hero_emphasis': 'A story to share.',
        'hero_copy': 'Rediscover the original Wordier favourites for ages 3–6, then meet Ivy’s Wonder Club and Leo’s Discovery Crew for connected early-reader adventures. Choose a five-book collection here, or open either bookshelf to browse individual stories.',
        'hero_note': '45 illustrated eBooks · Ages 3–6 · Individual $3.99 · 5-book collections $15',
        'hero_caption': 'Original favourites meet two curious new crews.',
        'hero_left_cover': 'bookshop/bramble-builds-a-bridge.png',
        'hero_left_alt': 'Bramble Builds a Bridge eBook cover',
        'hero_right_cover': 'bookshop/ivy-and-the-tiny-garden-door.jpg',
        'hero_right_alt': 'Ivy and the Tiny Garden Door eBook cover',
        'hero_front_cover': 'bookshop/leo-and-the-wobbly-treehouse.jpg',
        'hero_front_alt': 'Leo and the Wobbly Treehouse eBook cover',
        'primary_text': 'Explore collections',
        'primary_href': '#collections',
        'secondary_text': 'Browse individual books',
        'secondary_href': '#stories',
        'pdf_benefit': '45 illustrated PDF eBooks',
        'audience_answer': 'The original Wordier stories are designed for ages 3–6. The Leo and Ivy adventures are written for early readers aged 5–6. All work well for shared reading with a grown-up.',
        'signoff': 'Every shelf holds a new little world.',
    },
    'leo-ivy': {
        'page_title': 'Leo & Ivy Early-Reader eBooks | Wordier',
        'meta_description': 'Browse 20 illustrated Leo and Ivy early-reader PDF adventures for ages 5–6. Individual eBooks are $3.99.',
        'og_title': 'Meet the Wonder Club and Discovery Crew | Wordier',
        'og_description': 'Twenty illustrated early-reader adventures for ages 5–6, with vocabulary, reading questions and plenty of reasons to wonder.',
        'og_image': 'bookshop/ivy-wonder-club-books-01-05.jpg',
        'canonical_path': '/bookshop/leo-ivy/',
        'hero_eyebrow': 'Two series for curious early readers',
        'hero_line_one': 'Big questions.',
        'hero_line_two': 'Brave ideas.',
        'hero_emphasis': 'Shared adventures.',
        'hero_copy': 'Follow Ivy, Zara and Mae as the Wonder Club investigates kindly and creates together. Join Leo, Noah and Arlo as the Discovery Crew measures, tests and solves nature-rich mysteries.',
        'hero_note': '20 illustrated eBooks · Ages 5–6 · 20 pages each · Individual $3.99',
        'hero_caption': 'Two curious crews. Twenty wonderful adventures.',
        'hero_left_cover': 'bookshop/ivy-and-the-tiny-garden-door.jpg',
        'hero_left_alt': 'Ivy and the Tiny Garden Door eBook cover',
        'hero_right_cover': 'bookshop/ivy-and-the-wonder-club-fair.jpg',
        'hero_right_alt': 'Ivy and the Wonder Club Fair eBook cover',
        'hero_front_cover': 'bookshop/leo-and-the-wobbly-treehouse.jpg',
        'hero_front_alt': 'Leo and the Wobbly Treehouse eBook cover',
        'primary_text': 'Browse Leo & Ivy books',
        'primary_href': '#stories',
        'secondary_text': 'See every collection',
        'secondary_href': '/bookshop/#collections',
        'pdf_benefit': 'Illustrated 20-page PDF eBooks',
        'library_eyebrow': 'Pick a crew. Follow a clue.',
        'library_heading': 'Meet Ivy, Leo and their friends.',
        'library_intro': '20 connected early-reader adventures.',
        'search_placeholder': 'Find a title, a clue, a science mystery…',
        'book_meta': 'Digital PDF · 20 pages · Ages 5–6 · $3.99',
        'audience_answer': 'These connected adventures are designed for early readers aged 5–6 and work well for independent practice or shared reading with a parent, carer, teacher, or other grown-up.',
        'signoff': 'Look closely. Wonder kindly. Keep discovering.',
    },
    'originals': {
        'page_title': 'Original Children’s eBooks | Wordier',
        'meta_description': 'Browse 25 original illustrated Wordier PDF storybooks for ages 3–6, covering bedtime, feelings, friendship, nature and confidence.',
        'og_title': 'Little eBooks. Big discoveries. | Wordier',
        'og_description': 'Twenty-five original illustrated PDF eBooks for little readers and the grown-ups who read with them.',
        'og_image': 'bookshop/bedtime-sleep-stories.png',
        'canonical_path': '/bookshop/originals/',
        'hero_eyebrow': 'Twenty-five original Wordier favourites',
        'hero_line_one': 'Small stories.',
        'hero_line_two': 'Big feelings.',
        'hero_emphasis': 'Everyday wonder.',
        'hero_copy': 'Cosy nights. Brave hellos. Wonder-filled days. Discover beautifully illustrated digital PDF storybooks for the little moments that matter and the grown-ups who share them.',
        'hero_note': '25 illustrated eBooks · Ages 3–6 · Individual $3.99',
        'hero_caption': 'Cosy nights, brave hellos and wonder-filled days.',
        'hero_left_cover': 'bookshop/bramble-builds-a-bridge.png',
        'hero_left_alt': 'Bramble Builds a Bridge eBook cover',
        'hero_right_cover': 'bookshop/cleo-and-the-calm-down-garden.png',
        'hero_right_alt': 'Cleo and the Calm-Down Garden eBook cover',
        'hero_front_cover': 'bookshop/milo-and-the-moon.png',
        'hero_front_alt': 'Milo and the Moon eBook cover',
        'primary_text': 'Browse original books',
        'primary_href': '#stories',
        'secondary_text': 'See every collection',
        'secondary_href': '/bookshop/#collections',
        'pdf_benefit': '25 illustrated PDF eBooks',
        'library_eyebrow': 'Pick an eBook. Make a memory.',
        'library_heading': 'Meet the original bookshelf.',
        'library_intro': '25 gentle standalone adventures.',
        'search_placeholder': 'Find bedtime, feelings, friendship or nature…',
        'book_meta': 'Digital PDF · Ages 3–6 · $3.99',
        'audience_answer': 'The original Wordier stories are designed for children aged 3–6 and work beautifully as shared reading with a parent, carer, teacher, or other grown-up.',
        'signoff': 'Small eBooks. Big hearts.',
    },
}


def _load_catalog(library):
    source = CATALOG_SOURCES[library]
    path = Path(__file__).parent / 'data' / source['filename']
    with path.open(encoding='utf-8') as catalog_file:
        catalog = json.load(catalog_file)

    groups = {collection['slug']: collection for collection in catalog['collections']}
    for collection in catalog['collections']:
        collection['library'] = library

    for book in catalog['books']:
        collection = groups[book['collection']]
        book['library'] = library
        book['category'] = collection['short_title']
        book.setdefault('series', collection['title'])
        book.setdefault('book_number', None)
        book.setdefault('themes', '')

    for collection in catalog['collections']:
        collection['books'] = [
            book for book in catalog['books']
            if book['collection'] == collection['slug']
        ]

    catalog['book_count'] = len(catalog['books'])
    catalog['collection_count'] = len(catalog['collections'])
    return catalog


@lru_cache(maxsize=3)
def get_catalog(library=None):
    """Return one bookshelf, or the combined catalogue used by the shop landing page."""
    if library:
        return _load_catalog(library)

    shelves = [_load_catalog(key) for key in CATALOG_SOURCES]
    collections = [collection for shelf in shelves for collection in shelf['collections']]
    books = [book for shelf in shelves for book in shelf['books']]
    return {
        'collections': collections,
        'books': books,
        'book_count': len(books),
        'collection_count': len(collections),
    }


def _base_context(page_key):
    context = dict(PAGE_CONTENT[page_key])
    context['page_kind'] = 'main' if page_key == 'main' else 'library'
    context['library_key'] = None if page_key == 'main' else page_key
    return context


def bookshop(request):
    context = _base_context('main')
    context.update(get_catalog())
    context['library_groups'] = []
    for key, source in CATALOG_SOURCES.items():
        shelf = get_catalog(key)
        context['library_groups'].append({
            'key': key,
            'title': source['title'],
            'description': source['description'],
            'url': reverse(source['route_name']),
            'book_count': shelf['book_count'],
            'collections': shelf['collections'],
        })
    return render(request, 'bookshop.html', context)


def leo_ivy_bookshop(request):
    context = _base_context('leo-ivy')
    context.update(get_catalog('leo-ivy'))
    return render(request, 'bookshop.html', context)


def original_bookshop(request):
    context = _base_context('originals')
    context.update(get_catalog('originals'))
    return render(request, 'bookshop.html', context)
