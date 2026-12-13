import json

from django.test import SimpleTestCase
from django.urls import reverse


class ElementaryReviewTests(SimpleTestCase):
    def test_review_route_renders_all_questions_and_original_reading_contexts(self):
        self.assertEqual(reverse('elementary_review'), '/learn/elementary/review/')
        response = self.client.get(reverse('elementary_review'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'learn/elementary_review.html')
        html = response.content.decode()
        data = html.split('id="review-lessons-data" type="application/json">', 1)[1].split('</script>', 1)[0]
        lessons = json.loads(data)
        self.assertEqual(len(lessons), 100)
        self.assertEqual(sum(len(lesson['questions']) for lesson in lessons), 500)
        self.assertEqual(len([lesson for lesson in lessons if lesson.get('reading')]), 4)
        contraction = lessons[95]['questions'][4]
        self.assertEqual(contraction['option_labels']['292'], 'do not')
        self.assertTrue(all(lesson['url'].startswith('/learn/elementary/lessons/') for lesson in lessons))

    def test_course_and_lesson_results_offer_the_review_page(self):
        course = self.client.get(reverse('elementary_course'))
        self.assertContains(course, 'id="course-review-link"')
        self.assertContains(course, f'href="{reverse("elementary_review")}"')
        lesson = self.client.get(reverse('elementary_lesson', kwargs={'lesson_id': 'everyday-actions'}))
        self.assertContains(lesson, f'href="{reverse("elementary_review")}"')
        self.assertContains(lesson, '/static/learn/review_state.js')

    def test_review_has_resume_feedback_and_empty_states_without_a_reset_lesson_action(self):
        response = self.client.get(reverse('elementary_review'))
        for element_id in ('review-intro', 'review-options', 'review-feedback', 'review-reading', 'review-results', 'review-notice'):
            self.assertContains(response, f'id="{element_id}"')
        self.assertContains(response, 'Your lesson scores stay the same.')
        self.assertNotContains(response, 'restart-confirm')
        self.assertContains(response, '/static/learn/review.js')

    def test_both_review_pages_load_the_combined_mistake_source_and_link_back_to_tricky_words(self):
        response = self.client.get(reverse('elementary_review'))
        self.assertContains(response, 'missed answers from lessons and mixed reviews')
        html = response.content.decode()
        self.assertLess(html.index('/static/learn/set_review_state.js'), html.index('/static/learn/review_state.js'))
        mixed_response = self.client.get(reverse('elementary_set_review', kwargs={'set_id': 'everyday-foundations'}))
        self.assertContains(mixed_response, 'id="set-review-tricky-link"')
        self.assertContains(mixed_response, f'href="{reverse("elementary_review")}"')
