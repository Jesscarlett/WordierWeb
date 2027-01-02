from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase
from django.urls import reverse
from django.utils.html import escape

from .bookshop import get_catalog


class HomePageTests(SimpleTestCase):
    def test_home_variants_omit_affiliate_ads_and_disclosure(self):
        for path in ('/', reverse('home'), reverse('dict_view')):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertTemplateUsed(response, 'home.html')
                self.assertNotContains(response, 'amzn.to/')
                self.assertNotContains(response, 'link.amazon/')
                self.assertNotContains(response, 'Amazon Associate')
                self.assertNotRegex(response.content.decode(), r'/(prime|children|audio)(-s)?\.png')

    def test_shared_footer_keeps_disclosure_on_affiliate_pages(self):
        response = self.client.get(reverse('alpha'))
        self.assertContains(response, 'Amazon Associate')

    def test_both_app_stores_and_shop_are_featured_before_activities(self):
        html = self.client.get('/').content.decode()
        featured = html.split('<main ', 1)[1].split('id="paths"', 1)[0]
        self.assertIn('href="#apps"', html)
        self.assertIn('id="apps"', featured)
        self.assertIn(f'href="{reverse("bookshop")}"', featured)
        for app_id in ('id1600186527', 'id6744363021'):
            self.assertIn(f'/{app_id}"', featured)
        for package in ('org.jesscarlett.vocabugoapp', 'com.wordier.wordierjr'):
            self.assertIn(f'https://play.google.com/store/apps/details?id={package}"', featured)

    def test_home_activities_link_to_lessons_games_and_books(self):
        response = self.client.get('/')
        main = response.content.decode().split('<main ', 1)[1].split('</main>', 1)[0]
        for name in ('learn_home', 'vocabulary', 'hangman_junior', 'imposter', 'read', 'book', 'bookshop'):
            self.assertIn(f'href="{reverse(name)}"', main)
        for course in ('primary-writing', 'advanced-writing', 'adjectives'):
            self.assertIn(reverse('learn_course', args=[course]), main)


class DirectoryPageTests(SimpleTestCase):
    def test_directory_pages_link_back_to_the_home_app_section(self):
        for path in ('/dictionary/vocabulary', '/learn/', '/jokes_quotes', '/about'):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertContains(response, f'href="{reverse("home")}#apps"')
                self.assertContains(response, f'href="{reverse("bookshop")}"')
                self.assertNotContains(response, 'Amazon Associate')

    def test_about_keeps_app_privacy_and_support_links(self):
        response = self.client.get('/about')
        self.assertContains(response, 'href="https://apps.apple.com/us/app/wordier/id1600186527"')
        self.assertContains(response, f'href="{reverse("privacy")}"')
        self.assertContains(response, 'href="mailto:support@wordier.com.au"')
        self.assertContains(response, 'href="https://buymeacoffee.com/wordier"', count=1)

    def test_library_keeps_all_collections_and_extra_activities(self):
        response = self.client.get(reverse('vocabulary'))
        main = response.content.decode().split('<main ', 1)[1].split('</main>', 1)[0]
        self.assertIn(f'href="{reverse("fivehundredwords")}#500-words"', main)
        for name in ('sixhundredwords', 'sevenhundredwords', 'primary500', 'high600',
                     'onethousandadj', 'alpha', 'firstwords', 'pswords', 'seniorwords',
                     'fivehundredgame', 'elementary_course', 'elementary_review'):
            self.assertIn(f'href="{reverse(name)}"', main)

    def test_jokes_pair_each_question_with_its_own_hidden_answer(self):
        response = self.client.get('/jokes_quotes')
        cards = response.content.decode().split('class="joke-grid">', 1)[1].split('</details>')[:-1]
        self.assertEqual(len(cards), 8)
        for card, (question, answer) in zip(cards, response.context['jokes']):
            summary, punchline = card.split('</summary>')
            self.assertNotIn('<details open', summary)
            self.assertIn(escape(question), summary)
            self.assertIn(escape(answer.strip()), punchline)
        self.assertContains(response, f'href="{reverse("quotes")}"')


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
