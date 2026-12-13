import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from Scripts import audit_junior as audit


class JuniorAuditTests(unittest.TestCase):
    def setUp(self):
        self.extracted = audit.extract_legacy()
        self.catalog = json.loads((audit.ROOT / audit.CATALOG).read_text(encoding='utf-8'))
        self.elementary = json.loads((audit.ROOT / 'dictionary/data/elementary_words.json').read_text(encoding='utf-8'))
        self.stage2 = json.loads((audit.ROOT / 'static/700words.json').read_text(encoding='utf-8'))
        self.changes = json.loads((audit.ROOT / audit.DATA_NOTES).read_text(encoding='utf-8'))
        self.active = json.loads((audit.ROOT / 'dictionary/data/junior_lessons.json').read_text(encoding='utf-8'))

    def run_audit(self, catalog=None):
        return audit.audit_catalog(catalog or self.catalog, self.extracted, self.elementary, self.stage2,
                                   self.changes, self.active)

    def test_extraction_preserves_all_source_ids_labels_and_examples(self):
        self.assertEqual([word['id'] for word in self.catalog['words']], list(range(1, 601)))
        for current, original in zip(self.catalog['words'], self.extracted['words']):
            self.assertEqual(current['id'], original['id'])
            self.assertEqual(current['word'], original['word'])
            self.assertEqual(current.get('source_sentence', current['sentence']), original['sentence'])
        self.assertEqual(len({word['word'].casefold() for word in self.catalog['words']}), 600)
        self.assertTrue(all(word['sentence'].strip() for word in self.catalog['words']))

    def test_case_mismatch_is_resolved_without_renaming_true_or_rewriting_its_example(self):
        record = self.run_audit()['records'][69]
        self.assertEqual(record['word'], 'true')
        self.assertEqual(record['source_sentence_key'], 'TRUE')
        self.assertTrue(record['sentence_key_normalised'])
        self.assertEqual(record['example_form'], 'exact_target')

    def test_every_entry_has_an_audit_record_and_publication_counts_are_accurate(self):
        result = self.run_audit()
        self.assertEqual(len(result['records']), 600)
        self.assertEqual(result['summary']['meanings_to_author'], 0)
        self.assertEqual(result['summary']['active_lessons'], 120)
        self.assertEqual(result['summary']['recorded_editorial_changes'], 600)
        self.assertEqual(result['summary']['stage_2_overlap_labels'], 65)
        self.assertEqual(result['summary']['elementary_overlap_labels'], 3)
        self.assertEqual(result['status'], 'complete')

    def test_source_mutation_or_missing_entry_is_rejected(self):
        for change in (lambda words: words.pop(),
                       lambda words: words[0].update(word='renamed'),
                       lambda words: words[0].update(sentence='A different source example.')):
            altered = copy.deepcopy(self.catalog)
            change(altered['words'])
            with self.assertRaises(ValueError):
                self.run_audit(altered)

    def test_corrected_example_cannot_lose_its_original_provenance(self):
        altered = copy.deepcopy(self.catalog)
        next(word for word in altered['words'] if word['word'] == 'teach').pop('source_sentence')
        with self.assertRaisesRegex(ValueError, 'original example in provenance'):
            self.run_audit(altered)

    def test_inflections_are_separate_from_derivations_and_incorrect_usage(self):
        records = {record['word']: record for record in self.run_audit()['records']}
        self.assertEqual(records['blow']['example_form'], 'exact_target')
        self.assertEqual(records['blow']['source_observed_inflection'], 'blew')
        self.assertEqual(records['teach']['example_form'], 'exact_target')
        self.assertEqual(records['await']['notes'][0]['status'], 'applied')
        self.assertIn('teacher', records['teach']['source_sentence'])
        self.assertIn('teach', records['teach']['sentence'])
        self.assertEqual(records['teach']['notes'][0]['status'], 'applied')

    def test_function_words_and_apostrophes_are_not_forced_into_letter_scrambles(self):
        records = {record['word']: record for record in self.run_audit()['records']}
        for target in ('are', 'did', 'would', "don't", 'mine'):
            self.assertEqual(records[target]['suggested_teaching_mode'], 'sentence_patterns', target)

    def test_australian_display_spellings_are_audited_without_losing_source_labels(self):
        records = {record['word']: record for record in self.run_audit()['records']}
        for source, display in {'tire': 'tyre', 'center': 'centre', 'defense': 'defence',
                                'favor': 'favour', 'honor': 'honour', 'realize': 'realise',
                                'theater': 'theatre', 'behavior': 'behaviour'}.items():
            self.assertEqual(records[source]['display_word'], display)
            self.assertEqual(records[source]['example_form'], 'display_variant')
            self.assertEqual(records[source]['notes'][0]['status'], 'applied')
        self.assertFalse([note for record in records.values() for note in record['notes'] if note['status'] != 'applied'])

    def legacy_source(self, words=None, sentences=None):
        words = words or {str(w['id']): w['word'] for w in self.extracted['words']}
        if sentences is None:
            sentences = {w['source_sentence_key']: w['sentence'] for w in self.extracted['words']}
        # Executing/importing this file would fail. The extractor reads literals only.
        return "raise RuntimeError('Do not execute views')\nsh_word_dict = " + repr(words) + '\nsh_dict = ' + repr(sentences)

    def test_extraction_never_executes_legacy_views(self):
        with patch.object(Path, 'read_text', return_value=self.legacy_source()):
            self.assertEqual(audit.extract_legacy(), self.extracted)

    def test_missing_or_ambiguous_sentence_lookup_is_rejected(self):
        sentences = {w['source_sentence_key']: w['sentence'] for w in self.extracted['words']}
        for altered in ({k: v for k, v in sentences.items() if k != 'TRUE'},
                        {**sentences, 'true': 'A second example with the same normalised key.'}):
            with patch.object(Path, 'read_text', return_value=self.legacy_source(sentences=altered)):
                with self.assertRaises(ValueError):
                    audit.extract_legacy()

    def test_reports_reproduce_the_committed_artifacts(self):
        for path, expected in audit.build().items():
            self.assertEqual((audit.ROOT / path).read_text(encoding='utf-8'), expected, str(path))


if __name__ == '__main__':
    unittest.main()
