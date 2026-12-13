import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import resolve, reverse

from . import courses, learning


class SharedCourseTests(SimpleTestCase):
    def test_legacy_elementary_urls_keep_their_names_and_destinations(self):
        cases = [
            ('elementary_course', {}, '/learn/elementary/'),
            ('elementary_review', {}, '/learn/elementary/review/'),
            ('elementary_progress', {}, '/learn/elementary/progress/'),
            ('elementary_lesson', {'lesson_id': 'everyday-actions'}, '/learn/elementary/lessons/everyday-actions/'),
            ('elementary_set_review', {'set_id': 'everyday-foundations'}, '/learn/elementary/sets/everyday-foundations/review/'),
            ('elementary_lesson_scramble', {'lesson_id': 'everyday-actions'}, '/learn/elementary/lessons/everyday-actions/scramble/'),
        ]
        for name, kwargs, url in cases:
            with self.subTest(name=name):
                self.assertEqual(reverse(name, kwargs=kwargs), url)
                self.assertEqual(resolve(url).url_name, name)
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_chooser_shows_available_and_unpublished_courses_without_fake_lessons(self):
        response = self.client.get('/learn/')
        self.assertContains(response, 'Open Elementary lessons')
        self.assertContains(response, 'Open Junior lessons')
        self.assertContains(response, 'Open Stage 2 lessons')
        self.assertContains(response, '140 short lessons')
        self.assertContains(response, '28 sets')
        self.assertNotContains(response, 'planned lessons available')
        self.assertContains(response, '600 words')
        self.assertContains(response, '120 short lessons')
        overview = self.client.get('/learn/stage-2/')
        self.assertNotContains(overview, 'planned lessons are available now')
        self.assertContains(overview, 'course-lessons-data')

    def test_unpublished_course_players_and_unknown_courses_are_not_exposed(self):
        suffixes = ['review/', 'progress/', 'lessons/everyday-actions/',
                    'lessons/everyday-actions/scramble/', 'sets/everyday-foundations/review/']
        for course_id in ('missing-course',):
            for suffix in suffixes:
                with self.subTest(course=course_id, suffix=suffix):
                    self.assertEqual(self.client.get(f'/learn/{course_id}/{suffix}').status_code, 404)
        self.assertEqual(self.client.get('/learn/missing-course/').status_code, 404)

    def test_home_and_both_menus_link_to_the_course_chooser(self):
        response = self.client.get('/')
        html = response.content.decode()
        self.assertIn('href="/learn/">Learn vocabulary', html)
        self.assertIn('href="/learn/"', html.split('aria-label="Start learning vocabulary"', 1)[1].split('</div>', 1)[0])
        self.assertIn('<a class="quick-card" href="/learn/">', html)
        self.assertIn('href="/learn/"', html.split('aria-label="Main navigation"', 1)[1].split('</nav>', 1)[0])

    def test_elementary_content_and_question_identity_are_preserved(self):
        raw = json.loads(learning.COURSE_PATH.read_text(encoding='utf-8'))
        before = deepcopy(raw)
        current = learning.get_course('elementary')
        self.assertEqual(current, learning.get_elementary_course())
        for original, lesson in zip(raw['lessons'], current['lessons']):
            for field in ('id', 'revision', 'word_ids'):
                self.assertEqual(original[field], lesson[field])
            self.assertEqual([(q['word_id'], q['option_ids']) for q in original['questions']],
                             [(q['word_id'], q['option_ids']) for q in lesson['questions']])
            self.assertEqual(lesson['collection_id'], 'elementary')
        self.assertEqual(raw, before)


class PublishedCourseFixtureTests(SimpleTestCase):
    """Exercise another course without publishing invented Junior content."""

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        raw = json.loads(learning.COURSE_PATH.read_text(encoding='utf-8'))
        raw['id'] = 'junior'
        raw['title'] = 'Junior Vocabulary'
        raw['lessons'], raw['sets'] = raw['lessons'][:5], raw['sets'][:1]
        self.source = raw
        catalog = json.loads((courses.DATA_PATH / 'elementary_words.json').read_text(encoding='utf-8'))
        catalog['id'] = 'junior'
        self.catalog = catalog
        self.write_files()
        self.addCleanup(courses._load_file_course.cache_clear)
        definition = {**courses.COURSE_REGISTRY['junior'], 'status': 'available'}
        registry_patch = patch.dict(courses.COURSE_REGISTRY, {'junior': definition})
        registry_patch.start()
        self.addCleanup(registry_patch.stop)
        path_patch = patch.object(courses, 'DATA_PATH', self.folder)
        path_patch.start()
        self.addCleanup(path_patch.stop)

    def write_files(self):
        (self.folder / 'junior_lessons.json').write_text(json.dumps(self.source), encoding='utf-8')
        (self.folder / 'junior_words.json').write_text(json.dumps(self.catalog), encoding='utf-8')

    def payload(self, response, marker):
        html = response.content.decode()
        return json.loads(html.split(f'id="{marker}" type="application/json">')[1].split('</script>')[0])

    def test_same_views_and_templates_render_course_scoped_navigation_and_payloads(self):
        course = self.client.get('/learn/junior/')
        self.assertContains(course, 'Junior Vocabulary Lessons')
        lessons = self.payload(course, 'course-lessons-data')
        self.assertEqual(len(lessons), 5)
        for lesson in lessons:
            self.assertEqual(lesson['collection_id'], 'junior')
            self.assertTrue(lesson['url'].startswith('/learn/junior/lessons/'))
            self.assertTrue(lesson['scramble_url'].startswith('/learn/junior/lessons/'))
        for suffix, marker in [('lessons/everyday-actions/', 'lesson-data'),
                               ('review/', 'review-lessons-data'),
                               ('sets/everyday-foundations/review/', 'set-review-lessons-data'),
                               ('progress/', 'progress-lessons-data')]:
            response = self.client.get('/learn/junior/' + suffix)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'href="/learn/junior/"')
            payload = self.payload(response, marker)
            for lesson in payload if isinstance(payload, list) else [payload]:
                self.assertEqual(lesson['collection_id'], 'junior')
        progress = self.client.get('/learn/junior/progress/')
        self.assertContains(progress, 'Choose a Wordier Junior progress file')
        self.assertContains(progress, 'Other courses keep their progress')
        footer = progress.content.decode().split('<footer class="site-footer">', 1)[1]
        self.assertIn('href="/learn/junior/review/"', footer)
        self.assertNotIn('href="/learn/elementary/review/"', footer)
        scramble = self.client.get('/learn/junior/lessons/everyday-actions/scramble/')
        self.assertContains(scramble, 'href="/learn/junior/"')
        self.assertContains(scramble, '/learn/junior/lessons/everyday-actions/scramble/?word=2')

    def test_course_loader_refreshes_when_word_or_lesson_files_change(self):
        first = learning.get_course('junior')
        self.assertIs(first, learning.get_course('junior'))
        self.catalog['words'][67]['meaning'] = 'A refreshed test meaning with different length.'
        self.write_files()
        second = learning.get_course('junior')
        self.assertIsNot(first, second)
        self.assertEqual(second['lessons'][0]['words'][0]['meaning'], self.catalog['words'][67]['meaning'])
        self.source['lessons'][0]['title'] = 'A refreshed test title'
        self.write_files()
        self.assertEqual(learning.get_course('junior')['lessons'][0]['title'], 'A refreshed test title')

    def test_source_identity_and_authored_content_are_required_before_publication(self):
        self.source['id'] = 'elementary'
        self.write_files()
        with self.assertRaisesRegex(ValueError, 'registered collection ID'):
            learning.get_course('junior')
        self.source['id'] = 'junior'
        self.catalog['words'][67]['meaning'] = ''
        self.write_files()
        with self.assertRaisesRegex(ValueError, 'authored meanings'):
            learning.get_course('junior')

    def test_incomplete_mixed_review_sets_are_rejected(self):
        self.source['sets'][0]['lesson_ids'] = self.source['sets'][0]['lesson_ids'][:4]
        self.source['lessons'] = self.source['lessons'][:4]
        self.write_files()
        with self.assertRaisesRegex(ValueError, 'five lessons'):
            learning.get_course('junior')

    def test_duplicate_primary_word_placements_are_rejected(self):
        self.source['lessons'][1]['word_ids'] = self.source['lessons'][0]['word_ids'][:]
        self.source['lessons'][1]['questions'] = deepcopy(self.source['lessons'][0]['questions'])
        self.write_files()
        with self.assertRaisesRegex(ValueError, 'one primary lesson placement'):
            learning.get_course('junior')

    def test_elementary_presentation_overrides_do_not_leak_to_other_courses(self):
        raw = json.loads(learning.COURSE_PATH.read_text(encoding='utf-8'))
        raw['id'] = 'junior'
        raw['lessons'], raw['sets'] = raw['lessons'][15:20], raw['sets'][3:4]
        hydrated = courses.hydrate_course(raw, self.catalog)
        field = next(q for lesson in hydrated['lessons'] for q in lesson['questions'] if q['word_id'] == 143)
        original = next(q for lesson in raw['lessons'] for q in lesson['questions'] if q['word_id'] == 143)
        self.assertEqual(field['prompt'], original['prompt'])
        self.assertNotEqual(field['prompt'], learning.QUESTION_CLARIFICATIONS['field'])

    def test_non_available_registry_status_blocks_accidental_publication(self):
        with patch.dict(courses.COURSE_REGISTRY['junior'], {'status': 'preparing'}):
            with self.assertRaisesRegex(ValueError, 'Unpublished course content'):
                learning.get_course('junior')
