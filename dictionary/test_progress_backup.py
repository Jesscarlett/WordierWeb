import json

from django.test import SimpleTestCase
from django.urls import reverse


class ElementaryProgressBackupTests(SimpleTestCase):
    def test_progress_page_contains_current_lesson_metadata_and_backup_controls(self):
        self.assertEqual(reverse('elementary_progress'), '/learn/elementary/progress/')
        response = self.client.get(reverse('elementary_progress'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'learn/progress.html')
        html = response.content.decode()
        lessons = json.loads(html.split('id="progress-lessons-data" type="application/json">', 1)[1].split('</script>', 1)[0])
        self.assertEqual(len(lessons), 100)
        self.assertTrue(all(lesson['set_id'] and lesson['collection_id'] == 'elementary' for lesson in lessons))
        for element_id in ('progress-download', 'progress-file', 'progress-preview', 'progress-confirm', 'progress-restore'):
            self.assertContains(response, f'id="{element_id}"')

    def test_restore_requires_confirmation_and_explains_replacement(self):
        response = self.client.get(reverse('elementary_progress'))
        self.assertContains(response, 'Restoring replaces the Learn progress in this browser')
        self.assertContains(response, 'id="progress-confirm" type="checkbox"')
        self.assertContains(response, 'id="progress-restore" class="btn btn-primary" disabled')
        self.assertContains(response, 'The file is read in this browser.')
        self.assertNotContains(response, 'enctype="multipart/form-data"')

    def test_course_links_to_progress_and_loads_backup_dependencies_in_order(self):
        response = self.client.get(reverse('elementary_course'))
        self.assertContains(response, f'href="{reverse("elementary_progress")}"')
        page = self.client.get(reverse('elementary_progress')).content.decode()
        self.assertLess(page.index('/static/learn/set_review_state.js'), page.index('/static/learn/review_state.js'))
        self.assertLess(page.index('/static/learn/review_state.js'), page.index('/static/learn/progress_backup_state.js'))
