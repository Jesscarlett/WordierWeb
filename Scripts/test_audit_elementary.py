"""Run with: python -B -m unittest discover -s scripts -p test_audit_elementary.py"""

from copy import deepcopy
import unittest

from audit_elementary import build_audit, canonical_hash, generate, load_inputs, source_form, validate_map


class ElementaryContentAuditTests(unittest.TestCase):
    def setUp(self):
        self.catalog, self.active, self.plan, self.notes = load_inputs()

    def test_map_covers_every_source_id_once_without_activating_drafts(self):
        validate_map(self.catalog, self.active, self.plan, self.notes)
        placements = [word_id for lesson in self.plan['lessons'] for word_id in lesson['word_ids']]
        self.assertEqual(sorted(placements), list(range(1, 501)))
        self.assertEqual(sum(lesson['status'] == 'active' for lesson in self.plan['lessons']), 100)
        self.assertEqual(sum(lesson['status'] == 'planned' for lesson in self.plan['lessons']), 0)
        self.assertEqual(len(self.active['lessons']), 100)

    def test_duplicate_or_unknown_word_placements_are_rejected(self):
        for replacement in (self.plan['lessons'][0]['word_ids'][0], 999):
            with self.subTest(replacement=replacement):
                plan = deepcopy(self.plan)
                plan['lessons'][10]['word_ids'][0] = replacement
                with self.assertRaisesRegex(ValueError, 'exactly once'):
                    validate_map(self.catalog, self.active, plan, self.notes)

    def test_duplicate_lesson_ids_or_misordered_sets_are_rejected(self):
        plan = deepcopy(self.plan)
        plan['lessons'][10]['id'] = plan['lessons'][0]['id']
        with self.assertRaisesRegex(ValueError, 'unique'):
            validate_map(self.catalog, self.active, plan, self.notes)
        plan = deepcopy(self.plan)
        plan['sets'][2]['lesson_ids'].reverse()
        with self.assertRaisesRegex(ValueError, 'order exactly once'):
            validate_map(self.catalog, self.active, plan, self.notes)

    def test_set_membership_and_five_entry_lesson_size_are_checked(self):
        plan = deepcopy(self.plan)
        plan['lessons'][10]['set_id'] = plan['sets'][0]['id']
        with self.assertRaisesRegex(ValueError, 'membership'):
            validate_map(self.catalog, self.active, plan, self.notes)
        plan = deepcopy(self.plan)
        plan['lessons'][10]['word_ids'].pop()
        with self.assertRaisesRegex(ValueError, 'five primary'):
            validate_map(self.catalog, self.active, plan, self.notes)

    def test_existing_content_revision_and_word_order_are_locked(self):
        for field in ('revision', 'word_ids', 'description'):
            with self.subTest(field=field):
                active = deepcopy(self.active)
                lesson = active['lessons'][0]
                if field == 'revision':
                    lesson[field] += 1
                elif field == 'word_ids':
                    lesson[field].reverse()
                else:
                    lesson[field] += ' Changed.'
                with self.assertRaisesRegex(ValueError, 'active lesson changed'):
                    validate_map(self.catalog, active, self.plan, self.notes)

    def test_unreviewed_deactivation_is_rejected(self):
        plan = deepcopy(self.plan)
        plan['lessons'][40]['status'] = 'planned'
        with self.assertRaisesRegex(ValueError, 'active course changed|planning status'):
            validate_map(self.catalog, self.active, plan, self.notes)

    def test_original_lesson_baseline_rejects_drift_even_if_snapshot_is_refreshed(self):
        active = deepcopy(self.active)
        plan = deepcopy(self.plan)
        active['lessons'][0]['description'] += ' Changed.'
        plan['lessons'][0]['source_definition_sha256'] = canonical_hash(active['lessons'][0])
        with self.assertRaisesRegex(ValueError, 'originally preserved lesson changed'):
            validate_map(self.catalog, active, plan, self.notes)

    def test_original_word_records_are_preserved_alongside_the_lesson_definitions(self):
        catalog = deepcopy(self.catalog)
        next(word for word in catalog['words'] if word['id'] == 68)['sentence'] = 'A changed example.'
        with self.assertRaisesRegex(ValueError, 'preserved lesson word changed'):
            validate_map(catalog, self.active, self.plan, self.notes)

    def test_resolved_findings_keep_history_and_match_the_applied_source(self):
        audit = build_audit(self.catalog, self.active, self.plan, self.notes)
        records = {record['word_id']: record for record in audit['words']}
        for word_id in (16, 418, 57):
            self.assertEqual(records[word_id]['editorial_outcome'], 'resolved')
            resolution = records[word_id]['issues'][0]['resolution']
            self.assertNotEqual(resolution['previous_example'], resolution['applied_example'])
            self.assertEqual(resolution['applied_example'], records[word_id]['source_example'])
        notes = deepcopy(self.notes)
        next(issue for issue in notes['issues'] if issue['word_id'] == 16)['resolution']['applied_example'] = 'Not applied.'
        with self.assertRaisesRegex(ValueError, 'does not match the active source'):
            validate_map(self.catalog, self.active, self.plan, notes)

    def test_set_four_records_the_light_sense_decision_and_keeps_set_three_protected(self):
        audit = build_audit(self.catalog, self.active, self.plan, self.notes)
        light = next(record for record in audit['words'] if record['word_id'] == 253)
        self.assertEqual(light['editorial_outcome'], 'resolved')
        self.assertEqual(light['issues'][0]['resolution']['lesson_set'], 'the-world-around-us')
        catalog = deepcopy(self.catalog)
        next(word for word in catalog['words'] if word['id'] == 16)['sentence'] = 'An unintended change.'
        with self.assertRaisesRegex(ValueError, 'preserved lesson word changed'):
            validate_map(catalog, self.active, self.plan, self.notes)

    def test_set_five_records_art_correction_and_explicit_spelling_variant_decision(self):
        audit = build_audit(self.catalog, self.active, self.plan, self.notes)
        records = {record['word_id']: record for record in audit['words']}
        self.assertEqual(records[34]['editorial_outcome'], 'resolved')
        self.assertEqual(records[34]['source_example'], 'We make art by drawing and painting.')
        self.assertEqual(records[93]['word'], 'color')
        self.assertEqual(records[93]['editorial_outcome'], 'resolved')
        resolution = records[93]['issues'][0]['resolution']
        self.assertEqual(resolution['lesson_set'], 'play-and-creative-activities')
        self.assertIn('colour', resolution['detail'])
        self.assertTrue(any(decision['word_id'] == 93 for decision in self.notes['locale_decisions']))
        catalog = deepcopy(self.catalog)
        next(word for word in catalog['words'] if word['id'] == 253)['meaning'] = 'A changed meaning.'
        with self.assertRaisesRegex(ValueError, 'preserved lesson word changed'):
            validate_map(catalog, self.active, self.plan, self.notes)

    def test_set_six_resolves_sense_notes_and_protects_all_twenty_five_previous_lessons(self):
        audit = build_audit(self.catalog, self.active, self.plan, self.notes)
        records = {record['word_id']: record for record in audit['words']}
        for word_id in (162, 458, 78, 101, 115, 421):
            with self.subTest(word_id=word_id):
                self.assertEqual(records[word_id]['editorial_outcome'], 'resolved')
                resolution = records[word_id]['issues'][0]['resolution']
                self.assertEqual(resolution['lesson_set'], 'everyday-tasks')
                self.assertEqual(resolution['applied_example'], records[word_id]['source_example'])
        self.assertGreaterEqual(len(self.plan['preservation_baseline']['lessons']), 25)
        self.assertGreaterEqual(len(self.plan['preservation_baseline']['word_record_sha256']), 125)
        catalog = deepcopy(self.catalog)
        next(word for word in catalog['words'] if word['id'] == 93)['word'] = 'colour'
        with self.assertRaisesRegex(ValueError, 'preserved lesson word changed'):
            validate_map(catalog, self.active, self.plan, self.notes)
        active = deepcopy(self.active)
        plan = deepcopy(self.plan)
        active['lessons'][24]['questions'][0]['prompt'] += ' Changed.'
        plan['lessons'][24]['source_definition_sha256'] = canonical_hash(active['lessons'][24])
        with self.assertRaisesRegex(ValueError, 'originally preserved lesson changed'):
            validate_map(self.catalog, active, plan, self.notes)

    def test_set_seven_records_resolutions_and_keeps_set_six_content_protected(self):
        audit = build_audit(self.catalog, self.active, self.plan, self.notes)
        records = {record['word_id']: record for record in audit['words']}
        for word_id in (51, 125, 447, 235, 236, 299, 308):
            with self.subTest(word_id=word_id):
                self.assertEqual(records[word_id]['editorial_outcome'], 'resolved')
                self.assertEqual(records[word_id]['issues'][0]['resolution']['lesson_set'], 'routines-and-time')
        self.assertEqual(records[125]['source_example_form'], 'exact_token')
        self.assertIn('on time', records[447]['source_example'])
        self.assertGreaterEqual(len(self.plan['preservation_baseline']['lessons']), 30)
        catalog = deepcopy(self.catalog)
        next(word for word in catalog['words'] if word['id'] == 162)['meaning'] = 'To shape something.'
        with self.assertRaisesRegex(ValueError, 'preserved lesson word changed'):
            validate_map(catalog, self.active, self.plan, self.notes)
        active = deepcopy(self.active)
        plan = deepcopy(self.plan)
        active['lessons'][29]['questions'][0]['prompt'] += ' Changed.'
        plan['lessons'][29]['source_definition_sha256'] = canonical_hash(active['lessons'][29])
        with self.assertRaisesRegex(ValueError, 'originally preserved lesson changed'):
            validate_map(self.catalog, active, plan, self.notes)

    def test_set_eight_resolves_mind_grammar_with_an_explicit_sense_decision_and_preserves_set_seven(self):
        audit = build_audit(self.catalog, self.active, self.plan, self.notes)
        records = {record['word_id']: record for record in audit['words']}
        mind = records[278]
        self.assertEqual(mind['editorial_outcome'], 'resolved')
        resolution = mind['issues'][0]['resolution']
        self.assertEqual(resolution['previous_example'], 'Do you mind I take the seat?')
        self.assertIn('noun', resolution['detail'])
        self.assertEqual(resolution['applied_example'], mind['source_example'])
        self.assertEqual(resolution['lesson_set'], 'learning-and-solving-problems')
        self.assertGreaterEqual(len(self.plan['preservation_baseline']['lessons']), 35)
        catalog = deepcopy(self.catalog)
        next(word for word in catalog['words'] if word['id'] == 447)['sentence'] = 'A changed example.'
        with self.assertRaisesRegex(ValueError, 'preserved lesson word changed'):
            validate_map(catalog, self.active, self.plan, self.notes)
        active = deepcopy(self.active)
        plan = deepcopy(self.plan)
        active['lessons'][34]['questions'][0]['prompt'] += ' Changed.'
        plan['lessons'][34]['source_definition_sha256'] = canonical_hash(active['lessons'][34])
        with self.assertRaisesRegex(ValueError, 'originally preserved lesson changed'):
            validate_map(self.catalog, active, plan, self.notes)

    def test_form_checks_distinguish_missing_compound_inflected_and_bound_targets(self):
        cases = [
            ('her', 'She is my sister.', 'missing_target'),
            ('art', 'I like to draw and paint.', 'missing_target'),
            ('board', 'We wrote on the whiteboard.', 'compound_only'),
            ('out', 'We went outside.', 'compound_only'),
            ('adult', 'The adults helped.', 'inflected_or_derived'),
            ('stop', 'I stopped running.', 'inflected_or_derived'),
            ("n't", "I can't go today.", 'contraction_context'),
            ('I', 'I have a pencil.', 'exact_token'),
        ]
        for word, sentence, result in cases:
            with self.subTest(word=word):
                self.assertEqual(source_form(word, sentence), result)

    def test_word_audit_is_complete_and_preserves_editorial_nuance(self):
        audit = build_audit(self.catalog, self.active, self.plan, self.notes)
        self.assertEqual(len(audit['words']), 500)
        records = {record['word_id']: record for record in audit['words']}
        missing = {record['word_id'] for record in audit['words'] if record['source_example_form'] == 'missing_target'}
        self.assertEqual(missing, set())
        self.assertEqual(records[199]['editorial_outcome'], 'resolved')
        self.assertEqual(records[481]['editorial_outcome'], 'resolved')
        self.assertEqual(records[292]['practice_recommendation'], 'full_contractions_only')
        self.assertTrue(records[292]['legacy_scramble_included'])
        self.assertEqual(audit['summary']['legacy_scramble_incompatible_word_ids'], [292])
        self.assertEqual(audit['summary']['meanings_to_author'], 0)

    def test_generating_audit_does_not_mutate_loaded_inputs(self):
        originals = deepcopy((self.catalog, self.active, self.plan, self.notes))
        build_audit(self.catalog, self.active, self.plan, self.notes)
        self.assertEqual((self.catalog, self.active, self.plan, self.notes), originals)

    def test_all_new_findings_are_resolved_and_original_yard_note_is_preserved(self):
        future_ids = {word_id for lesson in self.active['lessons'][40:] for word_id in lesson['word_ids']}
        for issue in self.notes['issues']:
            if issue['word_id'] in future_ids:
                self.assertEqual(issue['status'], 'resolved')
        open_ids = {issue['word_id'] for issue in self.notes['issues'] if issue.get('status', 'open') == 'open'}
        self.assertEqual(open_ids, {492})
        self.assertEqual(len(self.plan['preservation_baseline']['lessons']), 40)
        self.assertEqual(len(self.plan['preservation_baseline']['word_record_sha256']), 200)

    def test_context_label_and_supported_reading_validation_rejects_incomplete_activities(self):
        for index, mutation, expected in [
            (49, lambda lesson: lesson.pop('reading'), 'needs a reading'),
            (95, lambda lesson: lesson.pop('word_labels'), 'full-form practice'),
            (95, lambda lesson: lesson['questions'][4]['option_labels'].pop('292'), 'labels must match'),
        ]:
            with self.subTest(index=index):
                active = deepcopy(self.active)
                plan = deepcopy(self.plan)
                mutation(active['lessons'][index])
                plan['lessons'][index]['source_definition_sha256'] = canonical_hash(active['lessons'][index])
                with self.assertRaisesRegex(ValueError, expected):
                    validate_map(self.catalog, active, plan, self.notes)

    def test_saved_reports_match_current_inputs_without_writing(self):
        summary = generate(check=True)
        self.assertEqual(summary['source_entries'], 500)
        self.assertEqual(summary['active_entries'], 500)


if __name__ == '__main__':
    unittest.main()
