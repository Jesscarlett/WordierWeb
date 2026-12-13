import json
from copy import deepcopy
from io import StringIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from . import elementary, learning


class ElementaryContentCacheTests(SimpleTestCase):
    def setUp(self):
        learning._load_elementary_course.cache_clear()
        self.course = json.loads(learning.COURSE_PATH.read_text(encoding='utf-8'))
        self.catalog = json.loads(elementary.CATALOG_PATH.read_text(encoding='utf-8'))

    def tearDown(self):
        learning._load_elementary_course.cache_clear()
        elementary._load_elementary_catalog.cache_clear()
        elementary.get_elementary_catalog()

    def mock_file(self, value):
        state = {'value': value}
        path = MagicMock()
        path.stat.return_value = SimpleNamespace(st_mtime_ns=1, st_size=100)
        path.open.side_effect = lambda **kwargs: StringIO(json.dumps(state['value']))
        return path, state

    def test_unchanged_course_reuses_the_cached_result(self):
        path, _ = self.mock_file(self.course)
        with patch.object(learning, 'COURSE_PATH', path):
            first = learning.get_elementary_course()
            second = learning.get_elementary_course()
        self.assertIs(first, second)
        self.assertEqual(path.open.call_count, 1)

    def test_completion_refreshes_an_already_cached_forty_lesson_course(self):
        previous = deepcopy(self.course)
        previous['lessons'] = previous['lessons'][:40]
        previous['sets'] = previous['sets'][:8]
        path, state = self.mock_file(previous)
        with patch.object(learning, 'COURSE_PATH', path):
            self.assertEqual(learning.get_elementary_course()['lesson_count'], 40)
            state['value'] = self.course
            path.stat.return_value.st_mtime_ns += 1
            updated = learning.get_elementary_course()
        self.assertEqual(updated['lesson_count'], 100)
        self.assertEqual(updated['sets'][8]['id'], 'feelings-and-experiences')
        self.assertEqual(updated['lessons'][40]['id'], 'feelings-and-wishes')
        self.assertEqual(path.open.call_count, 2)

    def test_word_file_updates_refresh_course_cards_and_existing_lookup_references(self):
        path, state = self.mock_file(deepcopy(self.catalog))
        existing_sentences = elementary.fh_dict
        with patch.object(elementary, 'CATALOG_PATH', path):
            original = learning.get_elementary_course()
            target = next(word for word in state['value']['words'] if word['id'] == 68)
            target['meaning'] = 'An updated test meaning.'
            target['sentence'] = 'An updated test example.'
            path.stat.return_value.st_mtime_ns += 1
            updated = learning.get_elementary_course()
            self.assertIsNot(original, updated)
            self.assertEqual(updated['lessons'][0]['words'][0]['meaning'], target['meaning'])
            self.assertEqual(updated['lessons'][0]['words'][0]['sentence'], target['sentence'])
            self.assertIs(existing_sentences, elementary.fh_dict)
            self.assertEqual(existing_sentences['build'], target['sentence'])
        self.assertEqual(path.open.call_count, 2)
