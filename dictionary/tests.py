from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase
from django.urls import reverse

from .bookshop import get_catalog


class BookshopCatalogTests(SimpleTestCase):
    def setUp(self):
        get_catalog.cache_clear()
        self.catalog = get_catalog()
        self.leo_ivy = get_catalog('leo-ivy')
        self.originals = get_catalog('originals')

    def tearDown(self):
        get_catalog.cache_clear()

    def test_combined_catalog_contains_both_bookshelves(self):
        self.assertEqual(self.catalog['book_count'], 45)
        self.assertEqual(self.catalog['collection_count'], 9)
        self.assertEqual(self.leo_ivy['book_count'], 20)
        self.assertEqual(self.leo_ivy['collection_count'], 4)
        self.assertEqual(self.originals['book_count'], 25)
        self.assertEqual(self.originals['collection_count'], 5)

        self.assertEqual(
            {book['series'] for book in self.leo_ivy['books']},
            {'Ivy and the Wonder Club', 'Leo and the Discovery Crew'},
        )

        for collection in self.catalog['collections']:
            with self.subTest(collection=collection['slug']):
                self.assertEqual(len(collection['books']), 5)
                self.assertRegex(collection['url'], r'^https://payhip\.com/b/[A-Za-z0-9]+$')

    def test_every_product_has_a_payhip_link_and_local_cover(self):
        static_root = Path(settings.BASE_DIR) / 'static'

        for book in self.catalog['books']:
            with self.subTest(book=book['slug']):
                self.assertRegex(book['url'], r'^https://payhip\.com/b/[A-Za-z0-9]+$')
                self.assertTrue((static_root / book['cover']).is_file())

        for collection in self.catalog['collections']:
            with self.subTest(collection=collection['slug']):
                self.assertTrue((static_root / collection['cover']).is_file())

    def test_main_bookshop_shows_every_collection_and_links_to_both_shelves(self):
        response = self.client.get(reverse('bookshop'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '45 illustrated eBooks')
        self.assertContains(response, 'Ivy and the Tiny Garden Door')
        self.assertContains(response, 'Leo and the Wobbly Treehouse')
        self.assertContains(response, 'Bramble Builds a Bridge')
        self.assertContains(response, '5 PDF eBooks · $15', count=9)
        self.assertContains(response, reverse('bookshop_leo_ivy'))
        self.assertContains(response, reverse('bookshop_originals'))
        self.assertNotContains(response, 'data-book-card')

    def test_leo_ivy_page_only_shows_new_individual_books(self):
        response = self.client.get(reverse('bookshop_leo_ivy'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '20 illustrated eBooks')
        self.assertContains(response, 'Ivy and the Tiny Garden Door')
        self.assertContains(response, 'Leo and the Wobbly Treehouse')
        self.assertNotContains(response, 'Bramble Builds a Bridge')
        self.assertContains(response, 'data-book-card', count=20)

    def test_original_page_only_shows_original_individual_books(self):
        response = self.client.get(reverse('bookshop_originals'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '25 illustrated eBooks')
        self.assertContains(response, 'Bramble Builds a Bridge')
        self.assertContains(response, 'Milo and the Moon')
        self.assertNotContains(response, 'Ivy and the Tiny Garden Door')
        self.assertContains(response, 'data-book-card', count=25)
