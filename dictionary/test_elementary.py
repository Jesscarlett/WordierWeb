import json
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse

from .elementary import get_elementary_catalog, fh_word_dict, fh_dict, fh_word_dict1


class ElementaryVocabularyTests(SimpleTestCase):
    def test_catalog_has_complete_ordered_learning_and_scramble_records(self):
        words = get_elementary_catalog()['words']
        self.assertEqual([entry['id'] for entry in words], list(range(1, 501)))
        self.assertEqual(len({entry['word'] for entry in words}), 500)
        self.assertTrue(all(entry['sentence'].strip() for entry in words))
        self.assertEqual(
            sorted(entry['scramble_order'] for entry in words if 'scramble_order' in entry),
            list(range(1, 473)),
        )

    def test_existing_helpers_use_the_catalog_words_and_sentences(self):
        for entry in get_elementary_catalog()['words']:
            with self.subTest(word=entry['word']):
                self.assertEqual(fh_word_dict[str(entry['id'])], entry['word'])
                self.assertEqual(fh_dict[entry['word']], entry['sentence'])
                if 'scramble_order' in entry:
                    self.assertEqual(
                        fh_word_dict1[str(entry['scramble_order'])], entry['word']
                    )

    def test_learning_page_starts_at_the_first_word_of_each_selected_module(self):
        words = get_elementary_catalog()['words']
        for module in range(1, 21):
            with self.subTest(module=module):
                with patch('dictionary.views.random.randrange', return_value=module):
                    response = self.client.get(reverse('fivehundredwords'))
                index = (module - 1) * 25
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context['fh_word'], words[index]['word'])
                self.assertEqual(
                    response.context['fh_module'],
                    f'Module {module} - Word {index + 1}',
                )
                self.assertEqual(response.context['fh_sentence'], '')

    def test_learning_page_embeds_one_catalog_and_keeps_existing_controls(self):
        response = self.client.get(reverse('fivehundredwords'))
        self.assertContains(response, 'id="elementary-words-data"', count=1)
        self.assertContains(response, '/static/elementary_words.js', count=1)
        html = response.content.decode()
        embedded = html.split('id="elementary-words-data" type="application/json">', 1)[1]
        embedded = embedded.split('</script>', 1)[0]
        self.assertEqual(json.loads(embedded), get_elementary_catalog()['words'])
        self.assertContains(response, 'onclick="last_word(); return false;"')
        self.assertContains(response, 'onclick="next_word(); return false;"')
        self.assertContains(response, 'onclick="show_sentence(); return false;"')
        self.assertContains(response, 'href="/fivehundredgame"')

    def test_scramble_still_uses_its_existing_pool_and_example_sentences(self):
        for game_number in (1, 236, 472):
            with self.subTest(game_number=game_number):
                with patch('dictionary.views.random.randint', return_value=game_number):
                    response = self.client.get(reverse('fivehundredgame'))
                word = fh_word_dict1[str(game_number)]
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context['fh_keyword'], word)
                self.assertEqual(response.context['fh_keysentence'], fh_dict[word])
