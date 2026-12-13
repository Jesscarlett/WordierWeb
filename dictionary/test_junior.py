import json

from django.test import SimpleTestCase
from django.urls import reverse

from .learning import get_course, get_elementary_course


class JuniorCourseTests(SimpleTestCase):
    def payload(self, response, marker):
        return json.loads(response.content.decode().split(f'id="{marker}" type="application/json">')[1].split('</script>')[0])

    def test_full_course_preserves_first_set_and_publishes_all_reserved_lessons(self):
        course = get_course('junior')
        self.assertEqual(course['lesson_count'], 120)
        self.assertEqual(course['word_count'], 600)
        self.assertEqual(course['planned_lesson_count'], 120)
        self.assertEqual([lesson['id'] for lesson in course['lessons'][:5]], [
            'learning-together', 'finding-useful-details', 'explaining-and-replying',
            'noticing-and-improving', 'facts-and-information'])
        self.assertEqual(len(course['sets']), 24)
        for lesson in course['lessons']:
            self.assertEqual(lesson['revision'], 1)
            self.assertEqual(lesson['collection_id'], 'junior')
            self.assertEqual(len(lesson['questions']), 5)
            self.assertTrue(all(word['meaning'] and word['sentence'] for word in lesson['words']))

    def test_course_and_chooser_show_the_complete_course(self):
        response = self.client.get('/learn/junior/')
        self.assertNotContains(response, 'planned lessons are available now')
        self.assertContains(response, 'data-lesson-card=', count=120)
        self.assertContains(response, 'data-set-review-link', count=24)
        self.assertContains(response, 'href="/learn/junior/lessons/close-family/"')
        chooser = self.client.get('/learn/')
        self.assertContains(chooser, 'Open Junior lessons')
        self.assertContains(chooser, '120 short lessons')
        junior_card = next(block for block in chooser.content.decode().split('</article>') if '<h2>Junior</h2>' in block)
        self.assertNotIn('First set available', junior_card)

    def test_all_lessons_link_to_the_next_including_original_set_boundary(self):
        course = get_course('junior')
        for index, lesson in enumerate(course['lessons']):
            response = self.client.get(reverse('learn_lesson', kwargs={'course_id': 'junior', 'lesson_id': lesson['id']}))
            self.assertEqual(response.status_code, 200)
            payload = self.payload(response, 'lesson-data')
            self.assertEqual(payload['collection_id'], 'junior')
            self.assertTrue(payload['url'].startswith('/learn/junior/'))
            if index < len(course['lessons']) - 1:
                self.assertEqual(payload['next_lesson']['title'], course['lessons'][index + 1]['title'])
            else:
                self.assertIsNone(payload['next_lesson'])
                self.assertNotContains(response, 'Next lesson:')

    def test_only_supported_first_set_lessons_offer_optional_scrambles(self):
        course = get_course('junior')
        self.assertEqual([lesson['allow_scramble'] for lesson in course['lessons'][:5]], [True, True, True, True, False])
        for lesson in course['lessons']:
            response = self.client.get(f"/learn/junior/lessons/{lesson['id']}/scramble/")
            self.assertEqual(response.status_code, 200 if lesson['allow_scramble'] else 404)

    def test_mixed_review_tricky_words_and_backup_use_only_published_junior_data(self):
        for url, marker in [('/learn/junior/review/', 'review-lessons-data'),
                            ('/learn/junior/sets/learning-and-clear-ideas/review/', 'set-review-lessons-data'),
                            ('/learn/junior/progress/', 'progress-lessons-data')]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            lessons = self.payload(response, marker)
            count = 5 if '/sets/' in url else 120
            self.assertEqual(len(lessons), count)
            self.assertTrue(all(lesson['collection_id'] == 'junior' for lesson in lessons))
            self.assertEqual(sum(len(lesson['questions']) for lesson in lessons), count * 5)
        for url in ['/learn/junior/lessons/missing/', '/learn/junior/sets/missing/review/']:
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_every_set_review_contains_only_its_own_five_lessons(self):
        course = get_course('junior')
        for group in course['sets']:
            response = self.client.get(f"/learn/junior/sets/{group['id']}/review/")
            self.assertEqual(response.status_code, 200)
            lessons = self.payload(response, 'set-review-lessons-data')
            self.assertEqual([lesson['id'] for lesson in lessons], group['lesson_ids'])

    def test_display_spellings_readings_and_pattern_lessons_have_no_legacy_letter_game(self):
        course = get_course('junior')
        for lesson in course['lessons']:
            if lesson['practice_mode'] != 'guided_vocabulary':
                self.assertFalse(lesson['allow_scramble'])
            for word in lesson['words']:
                if word.get('display_word') != word['word']:
                    self.assertFalse(lesson['allow_scramble'])
                    self.assertIn(word['display_word'], word['sentence'])
            if lesson['practice_mode'] == 'supported_context':
                text = lesson['reading']['text'].lower()
                for word in lesson['words']:
                    self.assertIn(word['display_word'].lower(), text)

    def test_elementary_remains_a_complete_separate_course(self):
        course = get_elementary_course()
        self.assertEqual((course['lesson_count'], course['word_count']), (100, 500))
        self.assertTrue(all(lesson['collection_id'] == 'elementary' for lesson in course['lessons']))
