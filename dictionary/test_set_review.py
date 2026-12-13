import json

from django.test import SimpleTestCase
from django.urls import reverse

from .learning import get_elementary_course


class ElementarySetReviewTests(SimpleTestCase):
    def test_every_set_has_a_review_page_with_only_its_five_lessons(self):
        for group in get_elementary_course()['sets']:
            with self.subTest(group=group['id']):
                url = reverse('elementary_set_review', kwargs={'set_id': group['id']})
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, 'learn/set_review.html')
                self.assertEqual([lesson['id'] for lesson in response.context['lessons']], group['lesson_ids'])
                self.assertEqual(sum(len(lesson['questions']) for lesson in response.context['lessons']), 25)
                self.assertContains(response, 'Ten questions, two from each lesson.')
                self.assertContains(response, '/static/learn/review_question.js')
                self.assertContains(response, f'href="{reverse("elementary_course")}#set-{group["id"]}"')

    def test_course_links_to_all_twenty_reviews_and_keeps_lesson_progress_separate(self):
        response = self.client.get(reverse('elementary_course'))
        self.assertContains(response, 'data-set-review-link', count=20)
        self.assertContains(response, 'data-set-review-status', count=20)
        for group in get_elementary_course()['sets']:
            self.assertContains(response, reverse('elementary_set_review', kwargs={'set_id': group['id']}))
        self.assertContains(response, 'data-lesson-card=', count=100)

    def test_short_forms_and_supported_readings_are_included_in_the_review_payload(self):
        course = get_elementary_course()
        for number in (15, 20):
            group = course['sets'][number - 1]
            response = self.client.get(reverse('elementary_set_review', kwargs={'set_id': group['id']}))
            html = response.content.decode()
            lessons = json.loads(html.split('id="set-review-lessons-data" type="application/json">', 1)[1].split('</script>', 1)[0])
            if number == 15:
                self.assertEqual(len([lesson for lesson in lessons if lesson.get('reading')]), 2)
            else:
                contraction = next(q for q in lessons[0]['questions'] if q['word_id'] == 292)
                self.assertEqual(contraction['option_labels']['292'], 'do not')
                self.assertIn("don't", lessons[0]['words'][4]['display_word'])

    def test_unknown_set_returns_not_found_without_falling_back_to_another_set(self):
        response = self.client.get(reverse('elementary_set_review', kwargs={'set_id': 'missing-set'}))
        self.assertEqual(response.status_code, 404)
