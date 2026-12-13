from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from Scripts import audit_stage2 as audit


class Stage2AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = audit.read_json(audit.ROOT / audit.CATALOG)
        cls.notes = audit.read_json(audit.ROOT / audit.NOTES)
        cls.extracted = audit.extract_source()

    def test_all_source_ids_meanings_and_examples_are_retained_verbatim(self):
        self.assertEqual(self.catalog, self.extracted)
        raw = audit.read_json(audit.ROOT / audit.SOURCE)
        self.assertEqual([w['id'] for w in self.catalog['words']], list(range(1, 701)))
        for word in self.catalog['words']:
            original = raw[str(word['id'])]
            self.assertEqual((word['word'], word['meaning'], word['sentence']),
                             (original['word'], original['mean'], original['sen']))

    def test_renaming_rewording_or_deleting_source_entries_is_rejected(self):
        for field, value in [('word', 'renamed'), ('meaning', 'A new definition.'), ('sentence', 'A new sentence.')]:
            changed = deepcopy(self.catalog)
            changed['words'][0][field] = value
            with self.assertRaisesRegex(ValueError, 'exactly preserve'):
                audit.validate_catalog(changed, self.extracted)
        changed['words'].pop()
        with self.assertRaises(ValueError):
            audit.validate_catalog(changed, self.extracted)

    def test_malformed_source_ids_duplicates_and_blank_fields_are_rejected(self):
        raw = audit.read_json(audit.ROOT / audit.SOURCE)
        changes = [lambda d: d.pop('700'), lambda d: d['2'].update(word=d['1']['word'].upper()),
                   lambda d: d['1'].update(mean=' '), lambda d: d['1'].pop('sen')]
        for change in changes:
            data = deepcopy(raw)
            change(data)
            with patch.object(Path, 'read_bytes', return_value=json.dumps(data).encode()):
                with self.assertRaises(ValueError):
                    audit.extract_source()

    def test_forms_do_not_confuse_derivations_with_the_target(self):
        words = {w['word']: w for w in self.catalog['words']}
        self.assertEqual(audit.example_form(words['geologist'])['kind'], 'inflected_target')
        self.assertEqual(audit.example_form(words['leaf'])['observed'], 'leaves')
        self.assertEqual(audit.example_form(words['compose'])['observed'], 'composing')
        for word in ['educate', 'observe', 'hydration', 'research', 'brave']:
            self.assertEqual(audit.example_form(words[word])['kind'], 'related_form_or_absent')
        self.assertEqual(audit.example_form(words['primeminister'])['kind'], 'display_form')

    def test_meaning_mismatches_are_flagged_even_when_word_forms_match(self):
        notes = {n['word']: n for n in self.notes['notes']}
        for label in ['chemistry', 'fit', 'landscape', 'capture', 'conclude', 'boundary']:
            self.assertIn(notes[label]['category'], ['sense_mismatch', 'assessment'])
        words = {w['word']: w for w in self.catalog['words']}
        self.assertEqual(audit.example_form(words['chemistry'])['kind'], 'exact_target')
        self.assertEqual(audit.example_form(words['fit'])['kind'], 'exact_target')

    def test_editorial_proposals_keep_originals_and_cannot_claim_to_be_applied(self):
        audit.validate_notes(self.notes, self.catalog)
        for field, value in [('status', 'applied'), ('source_sentence', 'Changed original.'), ('word_id', 9999)]:
            notes = deepcopy(self.notes)
            notes['notes'][0][field] = value
            with self.assertRaises(ValueError):
                audit.validate_notes(notes, self.catalog)

    def test_duplicate_or_conflicting_editorial_decisions_are_rejected(self):
        notes = deepcopy(self.notes)
        notes['notes'].append(deepcopy(notes['notes'][0]))
        with self.assertRaisesRegex(ValueError, 'IDs must be unique'):
            audit.validate_notes(notes, self.catalog)
        notes['notes'][-1].update(id='different-id', proposed_meaning='A contradictory sense.')
        with self.assertRaisesRegex(ValueError, 'agree on the chosen sense'):
            audit.validate_notes(notes, self.catalog)

    def test_audit_reports_separate_source_inventory_from_published_teaching_content(self):
        result = json.loads(audit.build()[audit.AUDIT])
        self.assertEqual(len(result['records']), 700)
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(result['summary']['published_lessons'], 140)
        self.assertEqual(result['summary']['published_words'], 700)
        self.assertEqual(result['summary']['applied_learn_fixes'], 69)
        self.assertEqual(result['summary']['pending_editorial_proposals'], 0)
        self.assertEqual(result['summary']['elementary_overlap_labels'], 11)
        self.assertEqual(result['summary']['junior_overlap_labels'], 65)
        self.assertEqual(sum(result['summary']['example_forms'].values()), 700)
        for record in result['records']:
            self.assertEqual(record['meaning_status'], 'learn_authored' if record['learn_word'] else 'source_meaning_not_learn_authored')
            if record['example_form']['kind'] == 'related_form_or_absent':
                self.assertTrue(record['editorial_proposals'])

    def test_display_variants_and_phrases_do_not_rename_source_words(self):
        self.assertEqual(audit.DISPLAY_LABELS['mountainrange'], 'mountain range')
        self.assertEqual(audit.DISPLAY_LABELS['theater'], 'theatre')
        self.assertEqual(audit.DISPLAY_LABELS['primenumber'], 'prime number')
        self.assertEqual(audit.DISPLAY_LABELS['counselor'], 'counsellor')
        self.assertTrue(all(w['word'] not in ['mountain range', 'theatre', 'prime number'] for w in self.catalog['words']))

    def test_reports_reproduce_the_saved_artifacts(self):
        for path, expected in audit.build().items():
            self.assertEqual((audit.ROOT / path).read_text(encoding='utf-8'), expected)

    def test_display_audit_reports_the_actual_learn_alias_separately_from_source(self):
        result = json.loads(audit.build()[audit.AUDIT])
        self.assertEqual(result['summary']['applied_learn_display_changes'], 26)
        self.assertEqual(result['summary']['pending_display_changes'], 0)
        theatre = next(r for r in result['records'] if r['id'] == 218)
        self.assertEqual(theatre['word'], 'theater')
        self.assertEqual(theatre['proposed_display_word'], 'theatre')
        self.assertEqual(theatre['display_change_status'], 'applied_to_learn')
        mountain_range = next(r for r in result['records'] if r['id'] == 139)
        self.assertEqual(mountain_range['word'], 'mountainrange')
        self.assertEqual(mountain_range['proposed_display_word'], 'mountain range')
        self.assertEqual(mountain_range['display_change_status'], 'applied_to_learn')
        for word_id, raw_label, display_label in [(634, 'testtube', 'test tube'), (127, 'x-ray', 'X-ray')]:
            record = next(r for r in result['records'] if r['id'] == word_id)
            self.assertEqual(record['word'], raw_label)
            self.assertEqual(record['proposed_display_word'], display_label)
            self.assertEqual(record['display_change_status'], 'applied_to_learn')
        active, teaching, ledger = audit.load_publication()
        changed = deepcopy(active)
        changed['lessons'][21]['word_labels'] = {}
        without_alias = audit.audit(self.catalog, self.notes, audit.read_json(audit.ROOT / audit.MAP),
                                   audit.read_json(audit.ROOT / 'dictionary/data/elementary_words.json'),
                                   audit.read_json(audit.ROOT / 'dictionary/data/junior_words.json'),
                                   (changed, teaching, ledger))
        theatre = next(r for r in without_alias['records'] if r['id'] == 218)
        self.assertEqual(theatre['display_change_status'], 'proposed_not_applied')


if __name__ == '__main__':
    unittest.main()
