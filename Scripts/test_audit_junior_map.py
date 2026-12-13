from copy import deepcopy
import unittest

from Scripts import audit_junior_map as audit


class JuniorMapTests(unittest.TestCase):
    def setUp(self):
        self.catalog, self.active, self.plan = audit.load_inputs()

    def validate(self, catalog=None, active=None, plan=None):
        return audit.validate_map(catalog or self.catalog, active or self.active, plan or self.plan)

    def test_all_six_hundred_entries_have_one_primary_placement(self):
        result = self.validate()
        self.assertEqual(result, {'mapped_words': 600, 'mapped_lessons': 120, 'mapped_sets': 24,
                                  'active_lessons': 120, 'active_words': 600, 'planned_lessons': 0, 'planned_words': 0})

    def test_missing_duplicate_or_unknown_placement_is_rejected(self):
        for replacement in (self.plan['lessons'][1]['word_ids'][0], 9999):
            altered = deepcopy(self.plan)
            altered['lessons'][0]['word_ids'][0] = replacement
            with self.assertRaisesRegex(ValueError, 'exactly once'):
                self.validate(plan=altered)

    def test_only_full_sets_may_be_published(self):
        altered = deepcopy(self.active)
        altered['lessons'].pop()
        with self.assertRaisesRegex(ValueError, 'complete five-lesson'):
            self.validate(active=altered)

    def test_planned_lesson_status_and_live_prefix_must_agree(self):
        altered = deepcopy(self.plan)
        altered['lessons'][5]['status'] = 'planned'
        with self.assertRaisesRegex(ValueError, 'publication status'):
            self.validate(plan=altered)

    def test_changed_first_set_questions_or_revisions_are_rejected(self):
        for key, value in [('revision', 2), ('title', 'A changed title')]:
            altered = deepcopy(self.active)
            altered['lessons'][0][key] = value
            with self.assertRaisesRegex(ValueError, 'active Junior lesson changed'):
                self.validate(active=altered)

    def test_changed_published_meaning_is_rejected(self):
        altered = deepcopy(self.catalog)
        target = next(word for word in altered['words'] if word['word'] == 'teach')
        target['meaning'] = 'A different taught sense.'
        with self.assertRaisesRegex(ValueError, 'preserved Junior word'):
            self.validate(catalog=altered)

    def test_original_word_preservation_snapshot_cannot_silently_lose_an_entry(self):
        altered = deepcopy(self.plan)
        altered['preservation_baseline']['word_hashes'].pop(next(iter(altered['preservation_baseline']['word_hashes'])))
        with self.assertRaisesRegex(ValueError, 'preservation snapshot is incomplete'):
            self.validate(plan=altered)

    def test_supported_topics_have_explicit_reading_requirements(self):
        supported = [lesson for lesson in self.plan['lessons'] if lesson['teaching_mode'] == 'supported_context']
        self.assertTrue(supported)
        self.assertTrue(all(lesson['authoring_requirement'] for lesson in supported))
        altered = deepcopy(self.plan)
        next(lesson for lesson in altered['lessons'] if lesson['teaching_mode'] == 'supported_context').pop('authoring_requirement')
        with self.assertRaisesRegex(ValueError, 'reading requirement'):
            self.validate(plan=altered)

    def test_first_set_contains_the_targeted_example_fixes_and_context_choices(self):
        by_word = {word['word']: word for word in self.catalog['words']}
        self.assertIn('teach', by_word['teach']['sentence'])
        self.assertNotIn('teacher', by_word['teach']['sentence'])
        self.assertIn('detail', by_word['detail']['sentence'])
        self.assertNotIn('devil', by_word['detail']['sentence'])
        self.assertEqual(by_word['true']['source_sentence_key'], 'TRUE')
        self.assertEqual(self.active['lessons'][4]['practice_mode'], 'sentence_patterns')
        self.assertTrue(all('option_labels' in question for question in self.active['lessons'][4]['questions']))

    def test_synonyms_are_not_used_as_opposing_meaning_answers(self):
        words = {word['word']: word['id'] for word in self.catalog['words']}
        questions = {q['word_id']: q for lesson in self.active['lessons'] for q in lesson['questions']}
        for left, right in [('woman', 'lady'), ('people', 'folks'), ('whole', 'entire'),
                            ('nearly', 'almost'), ('lawyer', 'attorney'), ('jail', 'prison'),
                            ('alike', 'similar'), ('choice', 'option'), ('took', 'brought')]:
            self.assertNotIn(words[right], questions[words[left]]['option_ids'])
            self.assertNotIn(words[left], questions[words[right]]['option_ids'])

    def test_remaining_lessons_use_new_contexts_and_complete_meaning_choices(self):
        words = {word['id']: word for word in self.catalog['words']}
        for lesson in self.active['lessons'][5:]:
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])
                self.assertEqual(set(question['option_labels']), {str(i) for i in question['option_ids']})
                self.assertEqual(len(set(question['option_labels'].values())), 3)
            if lesson['practice_mode'] == 'supported_context':
                for word_id in lesson['word_ids']:
                    word = words[word_id]
                    self.assertIn(word.get('display_word', word['word']).lower(), lesson['reading']['text'].lower())

    def test_document_reproduces_the_complete_current_map(self):
        expected, summary = audit.generate()
        self.assertEqual((audit.ROOT / audit.REPORT).read_text(encoding='utf-8'), expected)
        self.assertEqual(expected.count('### Set '), 24)
        self.assertEqual(summary['mapped_lessons'], 120)


if __name__ == '__main__':
    unittest.main()
