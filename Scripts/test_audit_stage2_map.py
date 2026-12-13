from copy import deepcopy
import unittest

from Scripts import audit_stage2_map as audit


class Stage2MapTests(unittest.TestCase):
    def setUp(self):
        self.catalog, self.notes, self.plan = (audit.read_json(audit.ROOT / p) for p in (audit.CATALOG, audit.NOTES, audit.MAP))

    def validate(self, plan=None):
        return audit.validate_map(self.catalog, self.notes, plan or self.plan)

    def test_all_700_words_have_one_placement_and_all_28_sets_are_published(self):
        summary = self.validate()
        self.assertEqual((summary['mapped_words'], summary['mapped_lessons'], summary['mapped_sets']), (700, 140, 28))
        self.assertEqual((summary['published_lessons'], summary['planned_lessons']), (140, 0))

    def test_duplicate_unknown_missing_or_noninteger_placements_are_rejected(self):
        for replacement in [self.plan['lessons'][1]['word_ids'][0], 9999, '12']:
            plan = deepcopy(self.plan)
            plan['lessons'][0]['word_ids'][0] = replacement
            with self.assertRaises(ValueError):
                self.validate(plan)
        plan = deepcopy(self.plan)
        plan['lessons'].pop()
        with self.assertRaises(ValueError):
            self.validate(plan)

    def test_duplicate_reserved_ids_and_incorrect_set_membership_are_rejected(self):
        plan = deepcopy(self.plan)
        plan['lessons'][1]['id'] = plan['lessons'][0]['id']
        with self.assertRaisesRegex(ValueError, 'IDs must be unique'):
            self.validate(plan)
        plan = deepcopy(self.plan)
        plan['lessons'][0]['set_id'] = plan['sets'][1]['id']
        with self.assertRaisesRegex(ValueError, 'membership disagree'):
            self.validate(plan)

    def test_published_map_rows_cannot_be_demoted_or_given_player_content(self):
        for update in [{'status': 'planned'}, {'revision': 1}, {'questions': []}]:
            plan = deepcopy(self.plan)
            plan['lessons'][70].update(update)
            with self.assertRaisesRegex(ValueError, 'publication status'):
                self.validate(plan)

    def test_all_protected_files_are_pinned_and_changed_hashes_are_rejected(self):
        plan = deepcopy(self.plan)
        self.assertEqual(len(plan['preserved_files']), 29)
        for course in ['elementary', 'junior']:
            self.assertIn(f'dictionary/data/{course}_lessons.json', plan['preserved_files'])
        self.assertIn('static/learn/lesson_state.js', plan['preserved_files'])
        self.assertIn('static/learn/progress_backup_state.js', plan['preserved_files'])
        plan['preserved_files']['dictionary/data/junior_lessons.json'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'protected existing file changed'):
            self.validate(plan)
        plan['preserved_files'].pop('static/learn/lesson_state.js')
        with self.assertRaisesRegex(ValueError, 'snapshot is incomplete'):
            self.validate(plan)

    def test_senses_and_relevant_editorial_proposals_cannot_be_dropped(self):
        for key in ['sense_plan', 'audit_note_ids']:
            plan = deepcopy(self.plan)
            target = next(l for l in plan['lessons'] if l['audit_note_ids'])
            if key == 'sense_plan':
                target[key].pop(next(iter(target[key])))
            else:
                target[key].pop()
            with self.assertRaises(ValueError):
                self.validate(plan)

    def test_each_cross_course_overlap_has_a_planned_purpose(self):
        plan = deepcopy(self.plan)
        target = next(l for l in plan['lessons'] if l['overlap_decisions'])
        target['overlap_decisions'].pop(next(iter(target['overlap_decisions'])))
        with self.assertRaisesRegex(ValueError, 'Every cross-course overlap'):
            self.validate(plan)
        words = {w['word']: w['id'] for w in self.catalog['words']}
        for label in ['court', 'civil', 'past', 'wonder', 'clear']:
            lesson = next(l for l in self.plan['lessons'] if words[label] in l['word_ids'])
            self.assertIn(str(words[label]), lesson['overlap_decisions'])

    def test_phrase_and_changed_spelling_targets_have_no_legacy_letter_game(self):
        for lesson in self.plan['lessons']:
            if lesson['proposed_word_labels']:
                self.assertNotEqual(lesson['teaching_mode'], 'guided_vocabulary')
        plan = deepcopy(self.plan)
        next(l for l in plan['lessons'] if l['proposed_word_labels'])['teaching_mode'] = 'guided_vocabulary'
        with self.assertRaises(ValueError):
            self.validate(plan)

    def test_context_topics_need_a_reading_brief_and_confusable_words_need_meaning_choices(self):
        plan = deepcopy(self.plan)
        next(l for l in plan['lessons'] if l['teaching_mode'] == 'supported_context').pop('reading_brief')
        with self.assertRaisesRegex(ValueError, 'supporting-reading brief'):
            self.validate(plan)
        plan = deepcopy(self.plan)
        plan['lessons'][0]['teaching_mode'] = 'guided_vocabulary'
        with self.assertRaisesRegex(ValueError, 'contextual meaning choices'):
            self.validate(plan)

    def test_report_contains_all_sets_and_explicit_sense_briefs(self):
        expected, _ = audit.generate()
        self.assertEqual(expected.count('### Set '), 28)
        self.assertEqual(expected.count('### Lesson '), 140)
        self.assertEqual((audit.ROOT / audit.REPORT).read_text(encoding='utf-8'), expected)

    def test_authored_examples_and_applied_fixes_keep_source_provenance(self):
        active, teaching, ledger = audit.load_publication()
        changed = deepcopy(teaching)
        changed['words'][0]['source_sentence'] = 'A replacement for the original.'
        with self.assertRaisesRegex(ValueError, 'provenance'):
            audit.validate_publication(self.catalog, self.notes, self.plan, active, changed, ledger)
        changed = deepcopy(ledger)
        entry = next(n for n in changed['notes'] if n['applied_audit_note_ids'])
        entry['applied_audit_note_ids'] = []
        with self.assertRaisesRegex(ValueError, 'applied authoring ledger'):
            audit.validate_publication(self.catalog, self.notes, self.plan, active, teaching, changed)

    def test_a_published_revision_change_cannot_bypass_first_set_preservation(self):
        active, teaching, ledger = audit.load_publication()
        active, plan = deepcopy(active), deepcopy(self.plan)
        active['lessons'][0]['revision'] += 1
        plan['lessons'][0]['source_revision'] += 1
        plan['lessons'][0]['source_definition_sha256'] = audit.canonical_hash(active['lessons'][0])
        with self.assertRaisesRegex(ValueError, 'preservation baseline'):
            audit.validate_publication(self.catalog, self.notes, plan, active, teaching, ledger)

    def test_existing_course_registry_definitions_are_also_pinned(self):
        plan = deepcopy(self.plan)
        plan['existing_course_definitions']['junior']['status'] = 'planned'
        with self.assertRaisesRegex(ValueError, 'existing course definition changed'):
            self.validate(plan)

    def test_each_later_set_cannot_lose_its_published_word_preservation_snapshot(self):
        for group in [g for g in self.plan['sets'] if g['status'] == 'active'][1:]:
            plan = deepcopy(self.plan)
            hashes = plan['set_preservation_baselines'][group['id']]['word_hashes']
            hashes.pop(next(iter(hashes)))
            with self.assertRaisesRegex(ValueError, 'published Stage 2 set preservation baseline'):
                self.validate(plan)

    def test_australian_display_labels_and_matching_examples_cannot_be_dropped(self):
        active, teaching, ledger = audit.load_publication()
        for labels in [{}, {'218': 'theater'}]:
            changed = deepcopy(active)
            changed['lessons'][21]['word_labels'] = labels
            with self.assertRaisesRegex(ValueError, 'Published display labels'):
                audit.validate_publication(self.catalog, self.notes, self.plan, changed, teaching, ledger)
        changed = deepcopy(teaching)
        theatre = next(w for w in changed['words'] if w['id'] == 218)
        theatre['sentence'] = theatre['sentence'].replace('theatre', 'theater')
        with self.assertRaisesRegex(ValueError, 'provenance or matching example'):
            audit.validate_publication(self.catalog, self.notes, self.plan, active, changed, ledger)


    def test_published_supported_context_lessons_cannot_lose_their_readings(self):
        active, teaching, ledger = audit.load_publication()
        for index, lesson in enumerate(active['lessons']):
            if lesson.get('practice_mode') != 'supported_context':
                continue
            changed, plan = deepcopy(active), deepcopy(self.plan)
            changed['lessons'][index].pop('reading')
            plan['lessons'][index]['source_definition_sha256'] = audit.canonical_hash(changed['lessons'][index])
            with self.assertRaisesRegex(ValueError, 'supporting reading'):
                audit.validate_publication(self.catalog, self.notes, plan, changed, teaching, ledger)


if __name__ == '__main__':
    unittest.main()
