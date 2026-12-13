import json
from collections import Counter
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse
from django.utils.html import escape

from .learning import get_elementary_course


class ElementaryLessonTests(SimpleTestCase):
    def test_course_has_five_hundred_distinct_words_and_complete_questions(self):
        course = get_elementary_course()
        self.assertEqual(course['id'], 'elementary')
        self.assertEqual(course['lesson_count'], 100)
        self.assertEqual(course['word_count'], 500)
        self.assertEqual(len({lesson['id'] for lesson in course['lessons']}), 100)
        all_word_ids = []
        for number, lesson in enumerate(course['lessons'], 1):
            with self.subTest(lesson=lesson['id']):
                self.assertEqual(lesson['number'], number)
                self.assertEqual(len(lesson['words']), 5)
                word_ids = {word['id'] for word in lesson['words']}
                all_word_ids.extend(word_ids)
                self.assertEqual(len(word_ids), 5)
                self.assertEqual({question['word_id'] for question in lesson['questions']}, word_ids)
                self.assertEqual(len(lesson['questions']), 5)
                self.assertTrue(all(word['meaning'].strip() and word['sentence'].strip() for word in lesson['words']))
                for question in lesson['questions']:
                    with self.subTest(question=question['word_id']):
                        self.assertEqual(len(question['option_ids']), 3)
                        self.assertEqual(len(set(question['option_ids'])), 3)
                        self.assertIn(question['word_id'], question['option_ids'])
                        self.assertTrue(set(question['option_ids']).issubset(word_ids))
                        self.assertEqual(question['prompt'].count('____'), 1)
                        self.assertTrue(question['feedback'].strip())
        self.assertEqual(len(set(all_word_ids)), 500)

    def test_sets_group_every_lesson_once_and_preserve_course_order(self):
        course = get_elementary_course()
        self.assertEqual(len(course['sets']), 20)
        grouped_ids = []
        for number, group in enumerate(course['sets'], 1):
            self.assertEqual(group['number'], number)
            self.assertEqual(group['lesson_count'], 5)
            self.assertEqual(group['word_count'], 25)
            self.assertEqual(group['first_lesson_number'], (number - 1) * 5 + 1)
            self.assertEqual(group['last_lesson_number'], number * 5)
            grouped_ids.extend(group['lesson_ids'])
            for lesson in course['lessons']:
                if lesson['id'] in group['lesson_ids']:
                    self.assertEqual(lesson['set_id'], group['id'])
                    self.assertEqual(lesson['set_number'], number)
                    self.assertEqual(lesson['set_title'], group['title'])
        self.assertEqual(grouped_ids, [lesson['id'] for lesson in course['lessons']])

    def test_first_lesson_keeps_its_saved_progress_identity_and_word_order(self):
        lesson = get_elementary_course()['lessons'][0]
        self.assertEqual(lesson['id'], 'everyday-actions')
        self.assertEqual(lesson['revision'], 1)
        self.assertEqual(
            [word['word'] for word in lesson['words']],
            ['build', 'carry', 'help', 'learn', 'share'],
        )

    def test_set_three_matches_the_reserved_content_map_and_has_explicit_word_senses(self):
        course = get_elementary_course()
        lessons = course['lessons'][10:15]
        self.assertEqual([lesson['id'] for lesson in lessons], [
            'people-and-growing', 'family-and-people', 'body-and-appearance',
            'arms-legs-and-actions', 'bodies-and-life',
        ])
        self.assertEqual([lesson['number'] for lesson in lessons], list(range(11, 16)))
        for lesson in lessons:
            self.assertEqual(lesson['revision'], 1)
            self.assertEqual(lesson['set_id'], 'people-and-the-body')
        first = lessons[0]
        kid = next(word for word in first['words'] if word['word'] == 'kid')
        self.assertIn('informal', kid['meaning'])
        question = next(question for question in first['questions'] if question['word_id'] == kid['id'])
        self.assertIn('informal', question['prompt'])
        child = next(word for word in first['words'] if word['word'] == 'child')
        question = next(question for question in first['questions'] if question['word_id'] == child['id'])
        self.assertIn('more formal than kid', question['prompt'])

    def test_set_three_source_examples_include_the_audited_corrections(self):
        words = {word['word']: word for lesson in get_elementary_course()['lessons'][10:15] for word in lesson['words']}
        self.assertEqual(words['age']['sentence'], 'My brother and I are the same age.')
        self.assertEqual(words['son']['sentence'], 'Their son is in my class.')
        self.assertEqual(words['blood']['sentence'], 'The diagram shows blood moving around the body.')
        self.assertNotIn('pressure', words['blood']['sentence'])
        self.assertEqual(words['wife']['sentence'], 'His wife is a teacher.')
        self.assertEqual(words['head']['sentence'], 'I wear a hat on my head.')
        self.assertEqual(words['body']['sentence'], 'My body needs food, water and rest.')

    def test_set_four_uses_the_reserved_ids_and_explicit_word_senses(self):
        lessons = get_elementary_course()['lessons'][15:20]
        self.assertEqual([lesson['id'] for lesson in lessons], [
            'outdoors-and-living-things', 'finding-directions', 'sky-and-light',
            'places-and-surroundings', 'size-and-depth',
        ])
        self.assertEqual([lesson['number'] for lesson in lessons], list(range(16, 21)))
        for lesson in lessons:
            self.assertEqual(lesson['revision'], 1)
            self.assertEqual(lesson['set_id'], 'the-world-around-us')
        words = {word['word']: word for lesson in lessons for word in lesson['words']}
        self.assertIn('see things', words['light']['meaning'])
        self.assertNotIn('weight', words['light']['meaning'])
        self.assertEqual(words['star']['sentence'], 'The star shone brightly in the night sky.')
        self.assertEqual(words['fish']['sentence'], 'A fish swam past the rocks.')
        self.assertEqual(words['wide']['sentence'], 'The bridge is wide enough for two cars.')
        self.assertEqual(words['size']['sentence'], 'The two boxes are the same size.')

    def test_opposite_compass_directions_have_correct_answers(self):
        lesson = get_elementary_course()['lessons'][16]
        words = {word['id']: word['word'] for word in lesson['words']}
        opposites = {'north': 'south', 'south': 'north', 'east': 'west', 'west': 'east'}
        for question, expected in zip(lesson['questions'][:4], ['north', 'south', 'east', 'west']):
            self.assertEqual(words[question['word_id']], expected)
            self.assertIn(question['word_id'], question['option_ids'])
            self.assertIn('opposite ' + opposites[expected], question['prompt'])

    def test_set_five_uses_reserved_ids_and_preserves_the_color_key_with_a_variant_note(self):
        lessons = get_elementary_course()['lessons'][20:25]
        self.assertEqual([lesson['id'] for lesson in lessons], [
            'playing-together', 'sports-and-games', 'making-art',
            'performing-and-making-models', 'music-and-sound',
        ])
        self.assertEqual([lesson['number'] for lesson in lessons], list(range(21, 26)))
        for lesson in lessons:
            self.assertEqual(lesson['revision'], 1)
            self.assertEqual(lesson['set_id'], 'play-and-creative-activities')
        art = lessons[2]
        color = next(word for word in art['words'] if word['id'] == 93)
        self.assertEqual(color['word'], 'color')
        self.assertIn('US spelling', color['meaning'])
        self.assertIn('colour', color['meaning'])
        question = next(question for question in art['questions'] if question['word_id'] == 93)
        self.assertIn('US spelling', question['prompt'])
        self.assertIn('Color and colour', question['feedback'])
        self.assertEqual(next(word for word in art['words'] if word['word'] == 'art')['sentence'],
                         'We make art by drawing and painting.')

    def test_sports_and_performance_questions_follow_the_authored_senses(self):
        lessons = get_elementary_course()['lessons']
        score = next(word for word in lessons[21]['words'] if word['word'] == 'score')
        self.assertIn('To win or gain points', score['meaning'])
        question = next(question for question in lessons[21]['questions'] if question['word_id'] == score['id'])
        self.assertIn('hopes to ____ a point', question['prompt'])
        show = next(word for word in lessons[23]['words'] if word['word'] == 'show')
        self.assertIn('demonstrate', show['meaning'])
        question = next(question for question in lessons[23]['questions'] if question['word_id'] == show['id'])
        self.assertIn('how you made the model', question['prompt'])

    def test_set_six_uses_reserved_ids_and_keeps_the_document_and_keyboard_senses(self):
        lessons = get_elementary_course()['lessons'][25:30]
        self.assertEqual([lesson['id'] for lesson in lessons], [
            'food-and-containers', 'making-and-creating', 'giving-and-placing',
            'hands-in-action', 'sorting-and-organising',
        ])
        self.assertEqual([lesson['number'] for lesson in lessons], list(range(26, 31)))
        for lesson in lessons:
            self.assertEqual(lesson['revision'], 1)
            self.assertEqual(lesson['set_id'], 'everyday-tasks')
        making = lessons[1]
        words = {word['word']: word for word in making['words']}
        self.assertIn('document', words['form']['meaning'])
        self.assertIn('keyboard', words['type']['meaning'])
        questions = {question['word_id']: question for question in making['questions']}
        self.assertIn('document', questions[162]['prompt'])
        self.assertIn('keyboard', questions[458]['prompt'])
        self.assertIn('does not mean to shape', questions[162]['feedback'])
        self.assertIn('does not mean a kind', questions[458]['feedback'])

    def test_set_six_action_questions_distinguish_directions_and_source_examples(self):
        lessons = get_elementary_course()['lessons'][25:30]
        questions = {question['word_id']: question for lesson in lessons for question in lesson['questions']}
        self.assertIn('towards the person speaking', questions[67]['prompt'])
        self.assertIn('away from its current place', questions[429]['prompt'])
        self.assertIn('away from you', questions[355]['prompt'])
        self.assertIn('towards you', questions[354]['prompt'])
        words = {word['word']: word for lesson in lessons for word in lesson['words']}
        self.assertEqual(words['cut']['sentence'], 'We cut the paper into small squares.')
        self.assertEqual(words['drop']['sentence'], 'Please do not drop the glass.')
        self.assertEqual(words['case']['sentence'], 'I keep my pencils in a case.')
        self.assertEqual(words['sort']['sentence'], 'We sort the toys by colour.')

    def test_set_seven_matches_reserved_ids_and_explains_time_and_word_senses(self):
        lessons = get_elementary_course()['lessons'][30:35]
        self.assertEqual([lesson['id'] for lesson in lessons], [
            'beginnings-and-endings', 'time-and-readiness', 'putting-events-in-order',
            'how-often', 'everyday-routines',
        ])
        self.assertEqual([lesson['number'] for lesson in lessons], list(range(31, 36)))
        for lesson in lessons:
            self.assertEqual(lesson['revision'], 1)
            self.assertEqual(lesson['set_id'], 'routines-and-time')
        words = {word['word']: word for lesson in lessons for word in lesson['words']}
        questions = {question['word_id']: question for lesson in lessons for question in lesson['questions']}
        self.assertEqual(words['begin']['sentence'], 'The game will begin after lunch.')
        self.assertEqual(words['end']['sentence'], 'We reached the end of the story.')
        self.assertIn('planned or expected time', questions[447]['feedback'])
        self.assertIn('On time', questions[447]['feedback'])
        self.assertIn('the action meaning shut', questions[90]['feedback'])
        self.assertIn('At any time', words['ever']['meaning'])
        self.assertIn('At no time', words['never']['meaning'])

    def test_overlapping_time_words_have_explicit_context_and_unambiguous_choices(self):
        lessons = get_elementary_course()['lessons'][30:35]
        for question in lessons[0]['questions']:
            self.assertFalse({235, 147}.issubset(question['option_ids']),
                             'Last and final are synonyms and must not compete in these questions.')
        timing = {question['word_id']: question for question in lessons[1]['questions']}
        self.assertIn('before the planned time', timing[118]['prompt'])
        self.assertIn('after the planned time', timing[236]['prompt'])
        frequency = {question['word_id']: question for question in lessons[3]['questions']}
        self.assertIn('one more time', frequency[15]['prompt'])
        self.assertIn('one time', frequency[319]['prompt'])
        self.assertIn('at any time', frequency[130]['prompt'])
        self.assertIn('not even once', frequency[296]['prompt'])

    def test_set_eight_matches_reserved_ids_and_aligns_the_mind_example_with_its_noun_sense(self):
        lessons = get_elementary_course()['lessons'][35:40]
        self.assertEqual([lesson['id'] for lesson in lessons], [
            'noticing-and-finding', 'thinking-and-planning', 'trying-and-learning',
            'checking-what-is-true', 'needs-and-abilities',
        ])
        self.assertEqual([lesson['number'] for lesson in lessons], list(range(36, 41)))
        for lesson in lessons:
            self.assertEqual(lesson['revision'], 1)
            self.assertEqual(lesson['set_id'], 'learning-and-solving-problems')
        mind = next(word for word in lessons[1]['words'] if word['id'] == 278)
        question = next(question for question in lessons[1]['questions'] if question['word_id'] == 278)
        self.assertIn('thinks', mind['meaning'])
        self.assertEqual(mind['sentence'], 'I can picture the garden in my mind.')
        self.assertIn('thinks and remembers', question['prompt'])
        self.assertIn('noun', question['feedback'])
        self.assertNotIn('Do you mind I take', mind['sentence'])

    def test_set_eight_distinguishes_search_success_and_certainty_from_evidence(self):
        lessons = get_elementary_course()['lessons'][35:40]
        questions = {question['word_id']: question for lesson in lessons for question in lesson['questions']}
        self.assertIn('after searching', questions[148]['prompt'])
        self.assertIn('more formal', questions[388]['prompt'])
        self.assertIn('does not mean you have found it', questions[388]['feedback'])
        self.assertIn('evidence', questions[353]['prompt'])
        self.assertIn('still be mistaken', questions[428]['feedback'])
        self.assertIn('does not automatically prove', questions[83]['feedback'])
        self.assertIn('required mark in a test', questions[337]['prompt'])
        self.assertIn('not what kind of person', questions[136]['feedback'])
        self.assertIn('necessary', questions[295]['prompt'])
        self.assertIn('whether or not it is necessary', questions[470]['prompt'])

    def test_course_has_its_own_route_and_links_to_the_existing_word_browser(self):
        url = reverse('elementary_course')
        self.assertEqual(url, '/learn/elementary/')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Things we do')
        self.assertContains(response, reverse('fivehundredwords') + '#500-words')
        self.assertContains(response, reverse('elementary_lesson', kwargs={'lesson_id': 'everyday-actions'}))
        self.assertContains(response, 'No account needed.')
        self.assertContains(response, '100 short lessons')
        self.assertContains(response, '500 everyday words')
        self.assertContains(response, 'data-lesson-card=', count=100)
        self.assertContains(response, 'data-set-id=', count=20)
        self.assertContains(response, 'id="course-completion"')

    def test_complete_course_has_all_six_modes_and_supported_readings(self):
        course = get_elementary_course()
        self.assertEqual(Counter(lesson['practice_mode'] for lesson in course['lessons']), {
            'guided_vocabulary': 77, 'sentence_patterns': 15, 'question_patterns': 2,
            'short_forms_and_contractions': 1, 'dialogue_choices': 1, 'supported_context': 4,
        })
        for lesson in course['lessons']:
            if lesson['practice_mode'] == 'supported_context':
                response = self.client.get(reverse('elementary_lesson', kwargs={'lesson_id': lesson['id']}))
                self.assertContains(response, escape(lesson['reading']['text']))
                self.assertContains(response, 'Read in context')
        source_ids = sorted(word['id'] for lesson in course['lessons'] for word in lesson['words'])
        self.assertEqual(source_ids, list(range(1, 501)))

    def test_short_forms_teach_complete_forms_without_renaming_legacy_keys(self):
        lesson = get_elementary_course()['lessons'][95]
        word = next(word for word in lesson['words'] if word['id'] == 292)
        self.assertEqual(word['word'], "n't")
        self.assertIn("don't", word['display_word'])
        question = next(question for question in lesson['questions'] if question['word_id'] == 292)
        self.assertEqual(question['option_labels']['292'], 'do not')
        self.assertNotIn("n't", question['option_labels'].values())
        self.assertFalse(lesson['allow_scramble'])
        self.assertEqual(get_elementary_course()['lessons'][96]['words'][2]['word'], 'ok')
        self.assertEqual(get_elementary_course()['lessons'][96]['words'][2]['display_word'], 'OK')

    def test_course_navigation_has_search_filter_and_collapsed_sets(self):
        response = self.client.get(reverse('elementary_course'))
        self.assertContains(response, 'id="lesson-search"')
        self.assertContains(response, 'id="lesson-set-filter"')
        self.assertContains(response, '<details class="learn-lesson-set"', count=20)
        self.assertContains(response, '/static/learn/course_navigation.js')

    def test_grouped_lesson_cards_and_set_links_are_all_rendered(self):
        response = self.client.get(reverse('elementary_course'))
        groups = response.context['lesson_sets']
        self.assertEqual(len(groups), 20)
        for group in groups:
            with self.subTest(group=group['id']):
                self.assertContains(response, f'value="{group["id"]}"')
                self.assertContains(response, f'id="set-{group["id"]}"')
                self.assertEqual(len(group['lessons']), 5)
                self.assertEqual([lesson['id'] for lesson in group['lessons']], group['lesson_ids'])
                for lesson in group['lessons']:
                    self.assertContains(response, f'data-lesson-card="{lesson["id"]}"', count=1)
        self.assertContains(response, 'Browse all 500 words', count=1)

    def test_all_lesson_pages_follow_the_course_order_and_offer_the_next_lesson(self):
        lessons = get_elementary_course()['lessons']
        for index, lesson in enumerate(lessons):
            with self.subTest(lesson=lesson['id']):
                response = self.client.get(reverse('elementary_lesson', kwargs={'lesson_id': lesson['id']}))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context['lesson']['number'], index + 1)
                if index < len(lessons) - 1:
                    following = response.context['lesson']['next_lesson']
                    self.assertEqual(following['title'], lessons[index + 1]['title'])
                    self.assertEqual(following['url'], reverse('elementary_lesson', kwargs={'lesson_id': lessons[index + 1]['id']}))
                    self.assertContains(response, 'Next lesson: ' + following['title'])
                else:
                    self.assertIsNone(response.context['lesson']['next_lesson'])
                    self.assertNotContains(response, 'Next lesson:')
                    self.assertContains(response, 'Back to lessons')

    def test_lesson_embeds_its_own_content_and_loads_the_shared_player(self):
        response = self.client.get(reverse('elementary_lesson', kwargs={'lesson_id': 'everyday-actions'}))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        data = html.split('id="lesson-data" type="application/json">', 1)[1].split('</script>', 1)[0]
        payload = json.loads(data)
        self.assertEqual(payload['id'], 'everyday-actions')
        self.assertEqual(len(payload['words']), 5)
        self.assertEqual(len(payload['questions']), 5)
        self.assertContains(response, '/static/learn/lesson_state.js', count=1)
        self.assertContains(response, '/static/learn/lesson.js?v=4', count=1)
        self.assertContains(response, 'id="restart-confirmation"')
        self.assertContains(response, reverse('elementary_course'))

    def test_unknown_lesson_returns_not_found(self):
        response = self.client.get(reverse('elementary_lesson', kwargs={'lesson_id': 'not-a-lesson'}))
        self.assertEqual(response.status_code, 404)

    def test_existing_elementary_page_links_to_lessons_and_keeps_word_browsing(self):
        response = self.client.get(reverse('fivehundredwords'))
        self.assertContains(response, reverse('elementary_course'))
        self.assertContains(response, 'Browse all words')
        self.assertContains(response, 'id="500-words"')
        self.assertEqual(len(response.context['elementary_words']), 500)


class ElementaryLessonScrambleTests(SimpleTestCase):
    def scramble_lessons(self):
        return [lesson for lesson in get_elementary_course()['lessons'] if lesson['allow_scramble']]

    def test_each_lesson_scramble_uses_only_its_five_words_in_order(self):
        for lesson in self.scramble_lessons():
            url = reverse('elementary_lesson_scramble', kwargs={'lesson_id': lesson['id']})
            for position, word in enumerate(lesson['words'], 1):
                with self.subTest(lesson=lesson['id'], position=position):
                    response = self.client.get(url, {'word': position})
                    self.assertEqual(response.status_code, 200)
                    self.assertTemplateUsed(response, 'fivehundredgame.html')
                    self.assertEqual(response.context['fh_keyword'], word['word'])
                    self.assertEqual(response.context['fh_keysentence'], word['sentence'])
                    self.assertEqual(response.context['fh_word_cell'], '__ ' * len(word['word']))
                    scrambled = response.context['fh_gameword'].replace(' ', '')
                    self.assertEqual(Counter(scrambled), Counter(word['word']))
                    self.assertNotEqual(scrambled, word['word'])
                    self.assertContains(response, escape(word['meaning']))
                    self.assertContains(response, f'Word {position} of 5')

    def test_lesson_results_link_to_the_corresponding_scramble(self):
        for lesson in self.scramble_lessons():
            with self.subTest(lesson=lesson['id']):
                response = self.client.get(reverse('elementary_lesson', kwargs={'lesson_id': lesson['id']}))
                url = reverse('elementary_lesson_scramble', kwargs={'lesson_id': lesson['id']})
                self.assertContains(response, f'href="{url}"')
                self.assertContains(response, 'Practise these words')
                self.assertEqual(response.context['lesson']['scramble_url'], url)

    def test_next_and_replay_stay_with_the_selected_lesson_and_returns_are_available(self):
        for lesson in self.scramble_lessons():
            with self.subTest(lesson=lesson['id']):
                url = reverse('elementary_lesson_scramble', kwargs={'lesson_id': lesson['id']})
                lesson_url = reverse('elementary_lesson', kwargs={'lesson_id': lesson['id']})
                first = self.client.get(url)
                self.assertEqual(first.context['scramble_position'], 1)
                self.assertEqual(first.context['scramble_next_url'], url + '?word=2#500-words')
                self.assertContains(first, f'href="{url}?word=2#500-words"')
                self.assertContains(first, f'href="{lesson_url}"')
                self.assertContains(first, f'href="{reverse("elementary_course")}"')
                self.assertNotContains(first, "location.hash='500-words'; location.reload();")
                last = self.client.get(url, {'word': 5})
                self.assertIsNone(last.context['scramble_next_url'])
                self.assertContains(last, f'href="{url}#500-words"')
                self.assertContains(last, 'Play again')
                self.assertNotContains(last, 'Next word')

    def test_context_lessons_do_not_offer_or_accept_a_letter_scramble(self):
        lessons = [lesson for lesson in get_elementary_course()['lessons'] if not lesson['allow_scramble']]
        self.assertEqual(len(lessons), 23)
        for lesson in lessons:
            with self.subTest(lesson=lesson['id']):
                response = self.client.get(reverse('elementary_lesson', kwargs={'lesson_id': lesson['id']}))
                self.assertIsNone(response.context['lesson']['scramble_url'])
                self.assertNotContains(response, 'Practise these words')
                self.assertEqual(self.client.get(reverse('elementary_lesson_scramble', kwargs={'lesson_id': lesson['id']})).status_code, 404)

    def test_unknown_lesson_does_not_fall_back_to_unrelated_words(self):
        response = self.client.get(reverse('elementary_lesson_scramble', kwargs={'lesson_id': 'not-a-lesson'}))
        self.assertEqual(response.status_code, 404)

    def test_invalid_word_positions_return_not_found(self):
        url = reverse('elementary_lesson_scramble', kwargs={'lesson_id': 'everyday-actions'})
        for position in ('0', '-1', '6', '1.5', 'invalid', ''):
            with self.subTest(position=position):
                self.assertEqual(self.client.get(url, {'word': position}).status_code, 404)

    def test_unchanged_random_shuffle_has_a_finite_different_fallback(self):
        url = reverse('elementary_lesson_scramble', kwargs={'lesson_id': 'everyday-objects'})
        with patch('dictionary.learning.random.shuffle', side_effect=lambda letters: None) as shuffle:
            response = self.client.get(url, {'word': 2})
        self.assertEqual(shuffle.call_count, 1)
        scrambled = response.context['fh_gameword'].replace(' ', '')
        self.assertEqual(response.context['fh_keyword'], 'book')
        self.assertNotEqual(scrambled, 'book')
        self.assertEqual(Counter(scrambled), Counter('book'))

    def test_standalone_scramble_keeps_its_existing_pool_and_next_control(self):
        from .elementary import fh_word_dict1

        url = reverse('fivehundredgame')
        for game_number in (1, 236, 472):
            with self.subTest(game_number=game_number):
                with patch('dictionary.views.random.randint', return_value=game_number):
                    response = self.client.get(url)
                self.assertEqual(response.context['fh_keyword'], fh_word_dict1[str(game_number)])
                self.assertNotIn('lesson', response.context)
                self.assertContains(response, '500 Word Scramble')
                self.assertContains(response, "location.hash='500-words'; location.reload();")
                self.assertNotContains(response, 'Back to lesson')
