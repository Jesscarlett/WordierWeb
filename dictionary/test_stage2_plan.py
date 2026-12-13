import json
from pathlib import Path

from django.test import SimpleTestCase
from django.utils.html import escape

from .courses import COURSE_REGISTRY
from .learning import get_course


class Stage2PublishedSetsTests(SimpleTestCase):
    def payload(self, response, marker):
        self.assertEqual(response.status_code, 200)
        return json.loads(response.content.decode().split(f'id="{marker}" type="application/json">')[1].split('</script>')[0])

    def test_all_140_reserved_lessons_and_700_words_are_live(self):
        plan = json.loads((Path(__file__).parent / 'data/stage2_content_map.json').read_text(encoding='utf-8'))
        course = get_course('stage-2')
        self.assertEqual(COURSE_REGISTRY['stage-2']['status'], 'available')
        self.assertEqual((course['lesson_count'], course['word_count'], len(course['sets'])), (140, 700, 28))
        self.assertEqual([l['id'] for l in course['lessons']], [l['id'] for l in plan['lessons']])
        self.assertEqual([l['word_ids'] for l in course['lessons']], [l['word_ids'] for l in plan['lessons']])
        self.assertEqual(plan['status'], 'complete')
        for course_id, count in [('elementary', 100), ('junior', 120)]:
            self.assertEqual(get_course(course_id)['lesson_count'], count)

    def test_course_lists_every_lesson_and_set_without_a_partial_publication_notice(self):
        page = self.client.get('/learn/stage-2/')
        self.assertNotContains(page, 'planned lessons are available now')
        self.assertContains(page, 'data-lesson-card=', count=140)
        self.assertContains(page, 'data-set-review-link', count=28)
        self.assertContains(page, 'Browse all 700 words')
        self.assertContains(page, '/learn/stage-2/lessons/arithmetic-and-calculation/')
        self.assertContains(page, '/learn/stage-2/lessons/choosing-what-works/')

    def test_all_lessons_link_across_set_boundaries_and_stop_at_lesson_140(self):
        course = get_course('stage-2')
        for index, lesson in enumerate(course['lessons']):
            page = self.client.get(f"/learn/stage-2/lessons/{lesson['id']}/")
            payload = self.payload(page, 'lesson-data')
            self.assertEqual(payload['collection_id'], 'stage-2')
            self.assertEqual(payload['revision'], 1)
            if index < len(course['lessons']) - 1:
                self.assertEqual(payload['next_lesson']['number'], index + 2)
            else:
                self.assertIsNone(payload['next_lesson'])
            for question in payload['questions']:
                self.assertEqual(set(question['option_labels']), {str(i) for i in question['option_ids']})
                self.assertEqual(len(set(question['option_labels'].values())), 3)

    def test_only_guided_lessons_offer_optional_letter_practice(self):
        course = get_course('stage-2')
        self.assertEqual([l['number'] for l in course['lessons'] if l['allow_scramble']],
                         [2, 3, 10, 13, 14, 18, 38, 78, 81, 86, 87, 89])
        for lesson in course['lessons']:
            page = self.client.get(f"/learn/stage-2/lessons/{lesson['id']}/scramble/")
            self.assertEqual(page.status_code, 200 if lesson['allow_scramble'] else 404)

    def test_mixed_tricky_and_backup_payloads_contain_only_the_published_course(self):
        for suffix, marker in [('review/', 'review-lessons-data'), ('progress/', 'progress-lessons-data'),
                               ('sets/learning-and-discovery/review/', 'set-review-lessons-data')]:
            lessons = self.payload(self.client.get('/learn/stage-2/' + suffix), marker)
            self.assertEqual(len(lessons), 5 if '/sets/' in '/' + suffix else 140)
            self.assertTrue(all(l['collection_id'] == 'stage-2' for l in lessons))
        page = self.client.get('/learn/stage-2/progress/')
        self.assertContains(page, 'Choose a Wordier Stage 2 progress file')
        self.assertContains(page, 'Other courses keep their progress')

    def test_unknown_lessons_and_sets_remain_unavailable(self):
        for suffix in ['lessons/not-a-lesson/', 'lessons/lesson-141/',
                       'sets/not-a-set/review/', 'sets/set-29/review/']:
            self.assertEqual(self.client.get('/learn/stage-2/' + suffix).status_code, 404)

    def test_first_set_models_the_listed_words_and_does_not_treat_evidence_as_proof(self):
        words = {w['word']: w for lesson in get_course('stage-2')['lessons'] for w in lesson['words']}
        for label, related in [('educate', 'Education'), ('observe', 'observation'), ('research', 'Researchers')]:
            self.assertIn(label, words[label]['sentence'])
            self.assertNotIn(related, words[label]['sentence'])
        question = get_course('stage-2')['lessons'][4]['questions'][4]
        self.assertIn('support or assess', words['evidence']['meaning'])
        self.assertIn('does not establish', question['feedback'])

    def test_each_mixed_review_contains_only_its_own_set(self):
        course = get_course('stage-2')
        for group in course['sets']:
            lessons = self.payload(self.client.get(f"/learn/stage-2/sets/{group['id']}/review/"), 'set-review-lessons-data')
            self.assertEqual([l['id'] for l in lessons], group['lesson_ids'])

    def test_set_two_applies_word_form_and_sense_fixes_without_inventing_synonym_differences(self):
        course = get_course('stage-2')
        words = {w['word']: w for l in course['lessons'][5:10] for w in l['words']}
        self.assertIn('communicate', words['communicate']['sentence'])
        self.assertNotIn('communication', words['communicate']['sentence'])
        self.assertEqual(words['doubt']['meaning'], 'A feeling of uncertainty about something.')
        self.assertEqual(words['belief']['meaning'], 'Something a person accepts as true.')
        self.assertIn('Reach a judgement', words['conclude']['meaning'])
        self.assertNotIn('presentation', words['conclude']['sentence'])
        reading = course['lessons'][5]['reading']['text']
        self.assertIn('conversation and dialogue can describe the same exchange', reading)

    def test_set_three_teaches_the_planned_story_sense_and_correct_poetry_definitions(self):
        lessons = get_course('stage-2')['lessons'][10:15]
        words = {w['word']: w for lesson in lessons for w in lesson['words']}
        self.assertIn('takes part in a story', words['character']['meaning'])
        self.assertNotIn('moral', words['character']['sentence'])
        self.assertIn('need not rhyme', words['poetry']['meaning'])
        self.assertIn("'like' or 'as'", words['simile']['meaning'])
        self.assertIn('Free verse need not rhyme or follow a fixed metre', lessons[3]['questions'][0]['feedback'])
        self.assertIn('Not every use of like or as makes a simile', lessons[3]['questions'][4]['feedback'])

    def test_set_three_handles_overlapping_text_categories_and_uses_new_question_contexts(self):
        lessons = get_course('stage-2')['lessons'][10:15]
        self.assertIn('a mystery novel is both fiction and literature', lessons[1]['reading']['text'])
        self.assertIn('a journalist can also be an author', lessons[0]['questions'][0]['feedback'])
        for lesson in lessons:
            words = {w['id']: w for w in lesson['words']}
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])
            if lesson.get('reading'):
                for word in lesson['words']:
                    self.assertIn(word['word'].lower(), lesson['reading']['text'].lower())

    def test_set_four_applies_art_senses_in_study_and_assessment(self):
        lessons = get_course('stage-2')['lessons'][15:20]
        words = {w['word']: w for lesson in lessons for w in lesson['words']}
        self.assertEqual(words['landscape']['meaning'], 'A picture showing an area of natural scenery.')
        self.assertEqual(words['landscape']['sentence'], 'The artist painted a landscape of the valley.')
        landscape = lessons[1]['questions'][4]
        self.assertIn('picture hanging above the desk', landscape['feedback'])
        self.assertIn('Describing art', words['abstract']['meaning'])
        self.assertIn('abstract painting', words['abstract']['sentence'])
        abstract = lessons[2]['questions'][4]
        self.assertIn('art style', abstract['feedback'])
        self.assertIn('process of planning', words['design']['meaning'])
        self.assertIn('used as a noun', lessons[3]['questions'][0]['feedback'])

    def test_set_four_allows_overlapping_art_labels_and_keeps_assessment_contexts_fresh(self):
        lessons = get_course('stage-2')['lessons'][15:20]
        self.assertIn('an illustrator can also be an artist', lessons[0]['questions'][0]['feedback'])
        self.assertIn('a sketch is a drawing', lessons[1]['reading']['text'])
        self.assertIn('a portrait can also be a painting', lessons[1]['reading']['text'])
        self.assertIn('judgement of exceptional quality', lessons[0]['questions'][3]['feedback'])
        self.assertIn('does not require everyone to agree', lessons[3]['questions'][2]['feedback'])
        self.assertIn('does not by itself mean they have no creativity', lessons[4]['questions'][4]['feedback'])
        for lesson in lessons:
            words = {w['id']: w for w in lesson['words']}
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])
            if lesson.get('reading'):
                for word in lesson['words']:
                    self.assertIn(word['word'].lower(), lesson['reading']['text'].lower())


    def test_set_five_uses_theatre_display_with_source_identity_and_meaning_practice(self):
        lesson = get_course('stage-2')['lessons'][21]
        theatre = next(w for w in lesson['words'] if w['id'] == 218)
        self.assertEqual((theatre['word'], theatre['display_word']), ('theater', 'theatre'))
        self.assertIn('theatre', theatre['sentence'])
        self.assertNotIn('theater', theatre['sentence'])
        self.assertFalse(lesson['allow_scramble'])
        self.assertIn('theatre', lesson['questions'][3]['prompt'])
        page = self.client.get('/learn/stage-2/lessons/sounds-and-performance-spaces/')
        payload = self.payload(page, 'lesson-data')
        self.assertEqual(payload['word_labels'], {'218': 'theatre'})

    def test_set_five_aligns_senses_and_allows_overlapping_roles_humour_and_events(self):
        lessons = get_course('stage-2')['lessons'][20:25]
        self.assertIn('creating and performing music can overlap', lessons[0]['reading']['text'])
        self.assertIn('Humorous, witty and jocular can overlap', lessons[2]['reading']['text'])
        self.assertIn('suspense', lessons[2]['words'][1]['meaning'])
        self.assertIn('rescue scene', lessons[2]['words'][1]['sentence'])
        self.assertIn('the words are not identical', lessons[4]['questions'][0]['feedback'])
        self.assertIn('those broader labels can also apply', lessons[4]['questions'][3]['feedback'])
        for lesson in lessons:
            words = {w['id']: w for w in lesson['words']}
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])
            if lesson.get('reading'):
                for word in lesson['words']:
                    self.assertIn(word['display_word'].lower(), lesson['reading']['text'].lower())


    def test_set_six_uses_the_reserved_personal_senses_and_word_classes(self):
        lessons = get_course('stage-2')['lessons'][25:30]
        words = {w['word']: w for lesson in lessons for w in lesson['words']}
        self.assertIn('kind in manner', words['gentle']['meaning'])
        self.assertNotIn('breeze', words['gentle']['sentence'])
        self.assertIn("coach's manner", lessons[2]['questions'][3]['feedback'])
        self.assertIn('noun here', lessons[3]['questions'][2]['feedback'])
        self.assertIn('adjective', lessons[3]['questions'][4]['feedback'])
        self.assertIn('adjective describing the environment', lessons[4]['questions'][3]['feedback'])
        self.assertIn('does not give certainty', lessons[3]['questions'][0]['feedback'])
        self.assertIn('does not require someone to ignore', lessons[3]['questions'][3]['feedback'])

    def test_set_six_handles_overlapping_qualities_and_uses_new_assessment_contexts(self):
        lessons = get_course('stage-2')['lessons'][25:30]
        self.assertIn('Friendship is one kind of relationship', lessons[0]['reading']['text'])
        self.assertIn('not just a shared location', lessons[0]['questions'][4]['feedback'])
        self.assertIn('descriptions do not exclude one another', lessons[1]['questions'][0]['feedback'])
        self.assertIn('not mutually exclusive labels', lessons[2]['questions'][2]['feedback'])
        self.assertIn('two ideas can overlap', lessons[4]['questions'][2]['feedback'])
        for lesson in lessons:
            words = {w['id']: w for w in lesson['words']}
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])
            if lesson.get('reading'):
                for word in lesson['words']:
                    self.assertIn(word['display_word'].lower(), lesson['reading']['text'].lower())


    def test_set_seven_applies_example_form_fixes_and_the_reserved_noun_senses(self):
        lessons = get_course('stage-2')['lessons'][30:35]
        words = {w['word']: w for lesson in lessons for w in lesson['words']}
        self.assertIn('felt jealous', words['jealous']['sentence'])
        self.assertNotIn('jealousy', words['jealous']['sentence'])
        self.assertEqual(words['delight']['sentence'], 'She smiled with delight when the letter arrived.')
        self.assertNotIn('delightful', words['delight']['sentence'])
        self.assertIn('noun naming the feeling', lessons[2]['questions'][2]['feedback'])
        self.assertIn('noun naming the visible expression', lessons[2]['questions'][4]['feedback'])
        self.assertIn('emotional atmosphere', words['mood']['meaning'])
        self.assertIn('scene', lessons[0]['questions'][2]['prompt'])
        self.assertIn('noun naming the outlook', lessons[4]['questions'][2]['feedback'])
        self.assertIn('Yearning is a noun', lessons[4]['questions'][3]['feedback'])
        self.assertIn('Yearn is a verb', lessons[4]['questions'][4]['feedback'])

    def test_set_seven_avoids_false_synonym_divisions_and_keeps_new_question_contexts(self):
        lessons = get_course('stage-2')['lessons'][30:35]
        self.assertIn('Feeling and emotion can overlap', lessons[0]['reading']['text'])
        self.assertIn('Anxious and nervous can describe the same experience', lessons[1]['reading']['text'])
        self.assertIn('Joyful and delighted can describe the same person', lessons[2]['reading']['text'])
        self.assertIn('Hopeful and optimistic can overlap', lessons[4]['reading']['text'])
        self.assertIn('neither word guarantees success', lessons[4]['questions'][0]['feedback'])
        for lesson in lessons:
            words = {w['id']: w for w in lesson['words']}
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])
            if lesson.get('reading'):
                for word in lesson['words']:
                    self.assertIn(word['display_word'].lower(), lesson['reading']['text'].lower())


    def test_set_eight_applies_brave_and_adventure_fixes_and_distinguishes_impossibility(self):
        lessons = get_course('stage-2')['lessons'][35:40]
        words = {w['word']: w for lesson in lessons for w in lesson['words']}
        self.assertEqual(words['brave']['meaning'], 'Willing to face difficulty or danger even when afraid.')
        self.assertIn('brave character', words['brave']['sentence'])
        self.assertNotIn('bravery', words['brave']['sentence'])
        self.assertEqual(words['adventure']['sentence'], 'Our adventure began with a walk through the forest.')
        self.assertNotIn('adventurer', words['adventure']['sentence'])
        self.assertIn('ordinary geometry', words['impossible']['sentence'])
        self.assertIn('contradicts its definition', lessons[2]['questions'][2]['feedback'])
        self.assertIn('does not guarantee success', lessons[2]['questions'][4]['feedback'])
        self.assertTrue(lessons[2]['allow_scramble'])

    def test_set_eight_keeps_overlapping_qualities_and_uses_new_assessment_contexts(self):
        lessons = get_course('stage-2')['lessons'][35:40]
        self.assertIn('Bravery and courage can overlap', lessons[0]['reading']['text'])
        self.assertIn('same trip', lessons[1]['reading']['text'])
        self.assertIn('Hazardous and dangerous can describe the same route', lessons[3]['reading']['text'])
        self.assertIn('may also be careful and cautious', lessons[3]['questions'][2]['feedback'])
        self.assertIn('does not mean harm has already occurred', lessons[3]['questions'][4]['feedback'])
        self.assertIn('both descriptions can apply', lessons[4]['questions'][2]['feedback'])
        for lesson in lessons:
            words = {w['id']: w for w in lesson['words']}
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])
            if lesson.get('reading'):
                for word in lesson['words']:
                    self.assertIn(word['display_word'].lower(), lesson['reading']['text'].lower())


    def test_set_nine_applies_content_adjective_fix_and_reserved_noun_and_verb_senses(self):
        lessons = get_course('stage-2')['lessons'][40:45]
        words = {w['word']: w for lesson in lessons for w in lesson['words']}
        self.assertEqual(words['content']['meaning'], 'Satisfied with how things are.')
        self.assertEqual(words['content']['sentence'], 'She felt content after a quiet afternoon.')
        self.assertIn('an adjective meaning satisfied', lessons[4]['questions'][2]['feedback'])
        self.assertIn('noun naming awe', lessons[3]['questions'][0]['feedback'])
        self.assertIn('Fascination is a noun', lessons[2]['questions'][1]['feedback'])
        self.assertIn('Fascinate is a verb', lessons[2]['questions'][2]['feedback'])
        self.assertIn('Keenness is a noun', lessons[1]['questions'][3]['feedback'])
        self.assertIn('Zealous is an adjective', lessons[1]['questions'][1]['feedback'])

    def test_set_nine_allows_overlapping_descriptions_without_fixed_intensity_scales(self):
        lessons = get_course('stage-2')['lessons'][40:45]
        self.assertIn('Eager and enthusiastic can describe the same person', lessons[0]['reading']['text'])
        self.assertIn('overlapping forms of enthusiasm', lessons[1]['reading']['text'])
        self.assertIn('not a precise measurement', lessons[1]['questions'][4]['feedback'])
        self.assertIn('does not imply that the surprise is pleasant', lessons[2]['questions'][4]['feedback'])
        self.assertIn('need not be happy or exciting', lessons[3]['questions'][3]['feedback'])
        self.assertIn('calm and happy at the same time', lessons[4]['questions'][3]['feedback'])
        for lesson in lessons:
            words = {w['id']: w for w in lesson['words']}
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])
            if lesson.get('reading'):
                for word in lesson['words']:
                    self.assertIn(word['display_word'].lower(), lesson['reading']['text'].lower())


    def test_set_ten_applies_quirky_and_garrulous_audit_fixes(self):
        lessons = get_course('stage-2')['lessons'][45:50]
        words = {w['word']: w for lesson in lessons for w in lesson['words']}
        self.assertEqual(words['quirky']['meaning'], 'Unusual in a distinctive or interesting way.')
        self.assertNotIn('quirky', words['quirky']['meaning'].lower())
        self.assertEqual(words['garrulous']['meaning'], 'Talking a great deal, sometimes more than others want.')
        self.assertIn('critical tone', lessons[4]['questions'][0]['feedback'])
        self.assertIn('Friendliness is not an essential part', lessons[4]['questions'][0]['feedback'])
        self.assertIn('lantern', words['radiant']['sentence'])
        self.assertIn('Dazzling is an adjective', lessons[2]['questions'][2]['feedback'])
        self.assertIn('Dazzle is a verb', lessons[2]['questions'][3]['feedback'])
        self.assertIn('can include reflected light', lessons[2]['questions'][4]['feedback'])

    def test_set_ten_handles_overlapping_descriptions_and_keeps_assessment_contexts_fresh(self):
        lessons = get_course('stage-2')['lessons'][45:50]
        self.assertIn('does not necessarily mean careless', lessons[0]['questions'][3]['feedback'])
        self.assertIn('object or building as well as a person', lessons[1]['questions'][1]['feedback'])
        self.assertIn('Vivid and vibrant can both describe', lessons[2]['reading']['text'])
        self.assertIn('does not establish uniqueness', lessons[3]['questions'][4]['feedback'])
        self.assertIn('Nimble and graceful can describe the same movement', lessons[4]['reading']['text'])
        self.assertIn('does not mean the shelf is indestructible', lessons[4]['questions'][3]['feedback'])
        for lesson in lessons:
            words = {w['id']: w for w in lesson['words']}
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])
            if lesson.get('reading'):
                for word in lesson['words']:
                    self.assertIn(word['display_word'].lower(), lesson['reading']['text'].lower())


    def test_set_eleven_applies_geography_fixes_and_avoids_false_scientific_guarantees(self):
        lessons = get_course('stage-2')['lessons'][50:55]
        words = {w['word']: w for lesson in lessons for w in lesson['words']}
        self.assertEqual(words['continent']['meaning'], "One of Earth's main large land areas.")
        self.assertNotIn('seven', words['continent']['meaning'])
        self.assertIn('very little precipitation', words['desert']['meaning'])
        self.assertIn('sand and heat are not requirements', lessons[1]['questions'][2]['feedback'])
        self.assertEqual(words['oasis']['meaning'], 'A place in a desert where water supports plant life.')
        self.assertEqual(words['coast']['meaning'], 'The land along the edge of a sea or ocean.')
        self.assertEqual(words['tsunami']['meaning'], 'A series of ocean waves caused by a large disturbance of the water.')
        self.assertIn('landslides', lessons[3]['questions'][4]['feedback'])
        self.assertIn('not every earthquake does so', lessons[3]['questions'][3]['feedback'])
        self.assertIn('shape is not required', lessons[3]['questions'][0]['feedback'])
        self.assertIn('long-term patterns', lessons[4]['questions'][0]['feedback'])
        self.assertIn('not a promise', lessons[4]['questions'][2]['feedback'])

    def test_set_eleven_delivers_five_readings_and_preserves_the_mountain_range_source_id(self):
        lessons = get_course('stage-2')['lessons'][50:55]
        mountain_range = next(w for w in lessons[0]['words'] if w['id'] == 139)
        self.assertEqual((mountain_range['word'], mountain_range['display_word']), ('mountainrange', 'mountain range'))
        self.assertIn('mountain range', mountain_range['sentence'])
        for lesson in lessons:
            self.assertEqual(lesson['practice_mode'], 'supported_context')
            self.assertFalse(lesson['allow_scramble'])
            page = self.client.get(f"/learn/stage-2/lessons/{lesson['id']}/")
            payload = self.payload(page, 'lesson-data')
            self.assertEqual(payload['reading'], lesson['reading'])
            self.assertContains(page, lesson['reading']['title'])
            words = {w['id']: w for w in lesson['words']}
            for word in words.values():
                self.assertIn(word['display_word'].lower(), lesson['reading']['text'].lower())
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])
        self.assertEqual(lessons[0]['word_labels'], {'139': 'mountain range'})


    def test_set_twelve_applies_seed_and_pollination_fixes_and_explains_plant_processes(self):
        lessons = get_course('stage-2')['lessons'][55:60]
        words = {w['word']: w for lesson in lessons for w in lesson['words']}
        self.assertIn('containing an embryo', words['seed']['meaning'])
        self.assertNotIn('small, hard', words['seed']['meaning'])
        self.assertIn('young plant at an early stage', lessons[1]['reading']['text'])
        self.assertEqual(words['pollination']['meaning'], "The transfer of pollen to a flower's stigma, which can enable fertilisation.")
        self.assertIn('not fertilisation itself', lessons[1]['questions'][4]['feedback'])
        self.assertIn('within a flower or between flowers', lessons[1]['questions'][4]['feedback'])
        self.assertIn('not guaranteed', lessons[1]['questions'][4]['feedback'])
        self.assertIn('make sugars from carbon dioxide and water', words['photosynthesis']['meaning'])
        self.assertEqual(words['compost']['meaning'], 'Decayed organic material used to improve soil.')
        self.assertIn('temperate rainforest', words['rainforest']['sentence'])
        self.assertIn('Tropical and temperate rainforests exist', lessons[4]['questions'][1]['feedback'])

    def test_set_twelve_supplies_five_readings_and_distinguishes_related_plant_words(self):
        lessons = get_course('stage-2')['lessons'][55:60]
        self.assertIn('Petal names one part of the flower', lessons[0]['questions'][3]['feedback'])
        self.assertIn('Nectar is the sugary liquid, not pollen', lessons[2]['questions'][2]['feedback'])
        self.assertIn('not mutually exclusive labels', lessons[3]['questions'][2]['feedback'])
        self.assertIn('does not simply mean abundant', lessons[3]['questions'][4]['feedback'])
        self.assertIn('connected rather than opposites', lessons[4]['questions'][4]['feedback'])
        for lesson in lessons:
            self.assertEqual(lesson['practice_mode'], 'supported_context')
            self.assertFalse(lesson['allow_scramble'])
            page = self.client.get(f"/learn/stage-2/lessons/{lesson['id']}/")
            self.assertEqual(self.payload(page, 'lesson-data')['reading'], lesson['reading'])
            self.assertContains(page, lesson['reading']['title'])
            words = {w['id']: w for w in lesson['words']}
            for word in words.values():
                self.assertIn(word['display_word'].lower(), lesson['reading']['text'].lower())
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])


    def test_set_thirteen_applies_word_form_fixes_and_preserves_planned_senses(self):
        lessons = get_course('stage-2')['lessons'][60:65]
        words = {w['word']: w for lesson in lessons for w in lesson['words']}
        self.assertEqual(words['carnivore']['sentence'], 'A lion is a carnivore.')
        self.assertNotIn('carnivorous', words['carnivore']['sentence'])
        self.assertEqual(words['migration']['sentence'], "The chart shows the birds' annual migration.")
        self.assertEqual(words['endangered']['meaning'], 'At risk of becoming extinct.')
        self.assertIn('adjective describing risk', lessons[3]['questions'][0]['feedback'])
        self.assertIn('not already extinct', lessons[3]['questions'][0]['feedback'])
        self.assertIn('Natural has the not-made-by-people sense', lessons[4]['questions'][0]['feedback'])
        self.assertIn('human-residents sense', lessons[4]['questions'][3]['feedback'])
        self.assertIn('physical weight sense', lessons[4]['questions'][4]['feedback'])

    def test_set_thirteen_provides_context_for_science_and_related_concepts(self):
        lessons = get_course('stage-2')['lessons'][60:65]
        self.assertIn('can be a predator when catching an insect', lessons[1]['questions'][1]['feedback'])
        self.assertIn('does not require both food types in every individual meal', lessons[1]['questions'][4]['feedback'])
        self.assertIn('inherited-feature sense', lessons[2]['questions'][1]['feedback'])
        self.assertIn('not simply another word for ordinary sleep', lessons[2]['questions'][2]['feedback'])
        self.assertIn('may still survive elsewhere', lessons[3]['questions'][1]['feedback'])
        self.assertIn('Conserve is broader than recycle', lessons[3]['questions'][4]['feedback'])
        for lesson in lessons:
            self.assertEqual(lesson['practice_mode'], 'supported_context')
            self.assertFalse(lesson['allow_scramble'])
            page = self.client.get(f"/learn/stage-2/lessons/{lesson['id']}/")
            self.assertEqual(self.payload(page, 'lesson-data')['reading'], lesson['reading'])
            self.assertContains(page, lesson['reading']['title'])
            words = {w['id']: w for w in lesson['words']}
            for word in words.values():
                self.assertIn(word['display_word'].lower(), lesson['reading']['text'].lower())
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])


    def test_set_fourteen_applies_scientific_sense_fixes_and_readable_display_labels(self):
        lessons = get_course('stage-2')['lessons'][65:70]
        words = {w['word']: w for lesson in lessons for w in lesson['words']}
        self.assertEqual(words['chemistry']['meaning'], 'The study of substances and how they behave and interact.')
        self.assertNotIn('actors', words['chemistry']['sentence'])
        self.assertIn('ordered internal structure', words['mineral']['meaning'])
        self.assertEqual(words['mineral']['sentence'], 'Quartz is a mineral found in many rocks.')
        self.assertEqual(words['molecule']['meaning'], 'A group of atoms bonded together as a unit.')
        self.assertIn('not all substances consist of separate molecules', lessons[2]['questions'][3]['feedback'])
        self.assertEqual(words['force']['meaning'], "A push or pull that can change an object's motion.")
        self.assertEqual((words['testtube']['id'], words['testtube']['display_word']), (634, 'test tube'))
        self.assertEqual((words['x-ray']['id'], words['x-ray']['display_word']), (127, 'X-ray'))
        self.assertEqual(lessons[3]['word_labels'], {'634': 'test tube'})
        self.assertEqual(lessons[4]['word_labels'], {'127': 'X-ray'})

    def test_set_fourteen_delivers_readings_and_limits_interpretations_to_the_evidence(self):
        lessons = get_course('stage-2')['lessons'][65:70]
        self.assertIn('Scientific is an adjective', lessons[0]['questions'][1]['feedback'])
        self.assertIn('Scientist names the person', lessons[0]['questions'][2]['feedback'])
        self.assertIn('not automatically a proven fact', lessons[0]['questions'][4]['feedback'])
        self.assertIn('Data and results can overlap', lessons[1]['reading']['text'])
        self.assertIn('does not promise identical measurements', lessons[1]['questions'][4]['feedback'])
        self.assertIn('not a synonym for energy', lessons[3]['questions'][1]['feedback'])
        self.assertIn('radiation in this sentence', lessons[4]['questions'][2]['feedback'])
        for lesson in lessons:
            self.assertEqual(lesson['practice_mode'], 'supported_context')
            self.assertFalse(lesson['allow_scramble'])
            page = self.client.get(f"/learn/stage-2/lessons/{lesson['id']}/")
            self.assertEqual(self.payload(page, 'lesson-data')['reading'], lesson['reading'])
            self.assertContains(page, escape(lesson['reading']['title']))
            words = {w['id']: w for w in lesson['words']}
            for word in words.values():
                self.assertIn(word['display_word'].lower(), lesson['reading']['text'].lower())
            for question in lesson['questions']:
                self.assertNotIn(words[question['word_id']]['sentence'], question['prompt'])


    def test_final_seventy_lessons_deliver_all_readings_and_fresh_meaning_questions(self):
        lessons = get_course('stage-2')['lessons'][70:]
        self.assertEqual(len(lessons), 70)
        for lesson in lessons:
            with self.subTest(lesson=lesson['id']):
                payload = self.payload(self.client.get(f"/learn/stage-2/lessons/{lesson['id']}/"), 'lesson-data')
                self.assertEqual(payload['reading'], lesson['reading'])
                self.assertGreater(len(lesson['reading']['text'].split()), 35)
                words = {w['id']: w for w in lesson['words']}
                for word in words.values():
                    self.assertIn(word['display_word'].casefold(), lesson['reading']['text'].casefold())
                    self.assertIn(word['display_word'].casefold(), word['sentence'].casefold())
                for question in lesson['questions']:
                    word = words[question['word_id']]
                    self.assertNotIn(word['sentence'], question['prompt'])
                    self.assertIn(word['display_word'].casefold(), question['prompt'].casefold())
                    self.assertTrue(question['feedback'])

    def test_final_maths_examples_separate_grouping_parts_and_dimensions(self):
        lessons = get_course('stage-2')['lessons']
        words = {w['word']: w for l in lessons[70:77] for w in l['words']}
        self.assertIn('equal groups', words['multiplication']['meaning'])
        self.assertIn('number of equal groups or the amount in each', words['division']['meaning'])
        self.assertIn('part compared with the whole', words['proportion']['meaning'])
        self.assertIn('positive whole', words['exponent']['meaning'])
        self.assertIn('One coordinate', lessons[74]['questions'][4]['feedback'])
        self.assertIn('square units', lessons[75]['reading']['text'])
        self.assertIn('Cubic units', lessons[76]['questions'][0]['feedback'])
        self.assertIn('does not guarantee', lessons[76]['questions'][2]['feedback'])
        self.assertIn('The number 1 is neither', lessons[73]['reading']['text'])

    def test_final_health_civic_and_financial_audit_decisions_are_explicit(self):
        lessons = get_course('stage-2')['lessons']
        self.assertIn('not every vaccine is injected', lessons[98]['questions'][1]['feedback'])
        self.assertIn('particular disease', lessons[97]['questions'][4]['feedback'])
        self.assertIn('not universal', lessons[122]['questions'][2]['feedback'])
        self.assertIn('differs from bail', lessons[122]['questions'][3]['feedback'])
        self.assertIn('does not state an outcome', lessons[117]['questions'][4]['feedback'])
        self.assertIn('not established guilt', lessons[121]['questions'][0]['feedback'])
        self.assertIn('single fluency threshold', lessons[131]['questions'][2]['feedback'])
        self.assertIn('humankind or humanity', lessons[102]['questions'][2]['feedback'])
        self.assertIn('costs', lessons[127]['questions'][1]['feedback'])
        self.assertIn('subtracting costs', lessons[127]['questions'][2]['feedback'])
        self.assertIn('general price level', lessons[129]['questions'][0]['feedback'])
        self.assertIn('overlaps with authentic', lessons[128]['questions'][3]['feedback'])
        self.assertIn('size or shape', lessons[139]['questions'][0]['feedback'])

    def test_all_26_readable_labels_preserve_raw_ids_and_have_no_legacy_scramble(self):
        from Scripts.audit_stage2 import DISPLAY_LABELS
        course = get_course('stage-2')
        aliases = []
        for lesson in course['lessons']:
            for word in lesson['words']:
                if word['word'] in DISPLAY_LABELS:
                    aliases.append(word)
                    self.assertEqual(word['display_word'], DISPLAY_LABELS[word['word']])
                    self.assertFalse(lesson['allow_scramble'])
        self.assertEqual(len(aliases), 26)
        self.assertEqual(len({w['id'] for w in aliases}), 26)


if __name__ == '__main__':
    import unittest
    unittest.main()
