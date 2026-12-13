import json

from django.test import SimpleTestCase
from django.urls import reverse

from .learning import COURSE_PATH, get_elementary_course


class LearnJourneyAuditTests(SimpleTestCase):
    def test_set_descriptions_are_readable_and_do_not_repeat_the_lesson_range(self):
        course = get_elementary_course()
        for group in course['sets'][8:]:
            with self.subTest(group=group['id']):
                self.assertNotIn('\u00c3', group['description'])
                self.assertNotIn('\ufffd', group['description'])
                self.assertFalse(group['description'].startswith('Lessons '))
                self.assertTrue(group['description'].strip())

    def test_question_clarifications_preserve_all_answer_keys_revisions_and_order(self):
        source = json.loads(COURSE_PATH.read_text(encoding='utf-8'))
        course = get_elementary_course()
        for saved, current in zip(source['lessons'], course['lessons']):
            self.assertEqual(saved['id'], current['id'])
            self.assertEqual(saved['revision'], current['revision'])
            self.assertEqual(saved['word_ids'], current['word_ids'])
            self.assertEqual([(q['word_id'], q['option_ids']) for q in saved['questions']],
                             [(q['word_id'], q['option_ids']) for q in current['questions']])
        field = next(q for lesson in course['lessons'] for q in lesson['questions'] if q['word_id'] == 143)
        such = next(q for lesson in course['lessons'] for q in lesson['questions'] if q['word_id'] == 427)
        self.assertIn('specific word for open land', field['prompt'])
        self.assertNotIn('degree-emphasis', such['prompt'])

    def test_course_has_one_recommended_action_and_lessons_group_optional_practice(self):
        response = self.client.get(reverse('elementary_course'))
        self.assertContains(response, 'id="course-next-copy"')
        self.assertContains(response, '/static/learn/course_recommendation.js')
        self.assertNotContains(response, 'class="learn-course-progress learn-review-entry"')
        self.assertContains(response, f'href="{reverse("elementary_progress")}"', count=1)
        lesson = self.client.get(reverse('elementary_lesson', kwargs={'lesson_id': 'everyday-actions'}))
        self.assertContains(lesson, '<summary>More practice options</summary>')
