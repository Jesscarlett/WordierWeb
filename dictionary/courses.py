"""Registered Learn collections and shared, course-independent lesson loading."""

import json
from functools import lru_cache
from pathlib import Path

from django.http import Http404


DATA_PATH = Path(__file__).parent / 'data'
COURSE_REGISTRY = {
    'elementary': {
        'id': 'elementary', 'label': 'Elementary', 'title': 'Elementary Vocabulary',
        'description': 'Build confidence with words you can use every day.',
        'status': 'available', 'source_word_count': 500,
        'library_route': 'fivehundredwords', 'library_fragment': '500-words',
        'headline': ['A few words.', 'A little more confidence.'],
        'introduction': 'Learn useful words, try them in sentences, and take another look at the ones you find tricky.',
    },
    'junior': {
        'id': 'junior', 'label': 'Junior', 'title': 'Junior Vocabulary',
        'description': 'Build on familiar words with new meanings, situations and sentence patterns.',
        'status': 'available', 'source_word_count': 600,
        'catalog_file': 'junior_words.json', 'lessons_file': 'junior_lessons.json',
        'library_route': 'sixhundredwords', 'library_fragment': '600-words',
        'headline': ['More words.', 'More ways to use them.'],
        'introduction': 'Explore meanings, choose words in context and revisit the ones you find tricky.',
    },
    'stage-2': {
        'id': 'stage-2', 'label': 'Stage 2', 'title': 'Stage 2 Vocabulary',
        'description': 'Explore precise word choices and meanings in reading and writing.',
        'status': 'available', 'source_word_count': 700,
        'catalog_file': 'stage2_teaching_words.json', 'lessons_file': 'stage2_lessons.json',
        'library_route': 'sevenhundredwords', 'library_fragment': '700-words',
        'headline': ['Choose your words.', 'Express more.'],
        'introduction': 'Read in context and discover the differences between related words.',
    },
    'primary-writing': {
        'id': 'primary-writing', 'label': 'Primary Writing', 'title': 'Primary Writing Vocabulary',
        'description': 'Choose words for vivid descriptions, clear reasons and persuasive writing.',
        'status': 'available', 'source_word_count': 500, 'learning_group': 'writing',
        'word_unit': 'word entries', 'word_summary': 'writing entries',
        'catalog_file': 'primary_writing_words.json', 'lessons_file': 'primary_writing_lessons.json',
        'library_route': 'primary500', 'library_fragment': 'p500s',
        'headline': ['Describe your ideas.', 'Give your words purpose.'],
        'introduction': 'Explore the Primary collection in five-word exercises: 250 descriptive entries and 250 persuasive entries. Try their meanings in context, then use them in a sentence of your own.',
    },
    'advanced-writing': {
        'id': 'advanced-writing', 'label': 'Advanced Writing', 'title': 'Advanced Writing Vocabulary',
        'description': 'Explore precise descriptions, nuanced ideas and vocabulary for a stronger argument.',
        'status': 'available', 'source_word_count': 600, 'learning_group': 'writing',
        'word_unit': 'word entries', 'word_summary': 'writing entries',
        'catalog_file': 'advanced_writing_words.json', 'lessons_file': 'advanced_writing_lessons.json',
        'library_route': 'high600', 'library_fragment': 'h600s',
        'headline': ['Choose precise words.', 'Shape a stronger argument.'],
        'introduction': 'Explore the Advanced collection in five-word exercises: 300 descriptive entries and 300 persuasive entries. Read examples, practise meaning and discover how each word can work in your writing.',
    },
    'adjectives': {
        'id': 'adjectives', 'label': 'Adjectives', 'title': 'Adjectives for Writing',
        'description': 'Build vivid descriptions and explore how descriptive words work in a sentence.',
        'status': 'available', 'source_word_count': 1150, 'learning_group': 'writing',
        'word_unit': 'entries', 'word_summary': 'descriptive entries',
        'catalog_file': 'adjective_words.json', 'lessons_file': 'adjective_lessons.json',
        'library_route': 'onethousandadj', 'library_fragment': '1000-adjs',
        'headline': ['Make your descriptions vivid.', 'Choose words with care.'],
        'introduction': 'Explore the full collection known as 1000 Adjectives: 1,150 descriptive entries in 230 five-word exercises. Learn adjectives and related word forms, with examples and usage notes, then try a sentence of your own.',
    },
}


def get_definition(course_id):
    # Only registered IDs select files; a URL can never supply a filesystem path.
    try:
        return COURSE_REGISTRY[course_id]
    except KeyError:
        raise Http404('This Learn course could not be found.')


def hydrate_course(source, catalog, *, set_descriptions=None, question_clarifications=None):
    """Build the same player payload for every published collection.

    Presentation overrides are explicitly supplied by the caller so Elementary
    corrections cannot leak into another collection that uses the same word.
    """
    set_descriptions = set_descriptions or {}
    question_clarifications = question_clarifications or {}
    words = {entry['id']: entry for entry in catalog['words']}
    if len(words) != len(catalog['words']):
        raise ValueError('Word IDs must be unique within a course.')
    lesson_ids = [lesson['id'] for lesson in source['lessons']]
    set_ids = [group['id'] for group in source['sets']]
    if len(set(lesson_ids)) != len(lesson_ids) or len(set(set_ids)) != len(set_ids):
        raise ValueError('Lesson and set IDs must be unique within a course.')
    lessons = []
    for number, definition in enumerate(source['lessons'], 1):
        ids = definition['word_ids']
        questions = definition['questions']
        if (len(ids) != 5 or len(set(ids)) != 5 or not set(ids).issubset(words) or
                len(questions) != 5 or {q['word_id'] for q in questions} != set(ids)):
            raise ValueError('Each lesson needs five known words and one question for each word.')
        if type(definition['revision']) is not int or definition['revision'] < 1:
            raise ValueError('Each lesson needs a positive revision.')
        for question in questions:
            options = question['option_ids']
            if (len(options) != 3 or len(set(options)) != 3 or
                    question['word_id'] not in options or not set(options).issubset(ids) or
                    not question['prompt'].strip() or not question['feedback'].strip()):
                raise ValueError('Questions need three valid choices, a prompt and feedback.')
        lesson_words = [
            {key: words[word_id][key] for key in ('id', 'word', 'meaning', 'sentence')}
            for word_id in ids
        ]
        if any(not word['meaning'].strip() or not word['sentence'].strip() for word in lesson_words):
            raise ValueError('Published lesson words need authored meanings and examples.')
        for word in lesson_words:
            word['display_word'] = definition.get('word_labels', {}).get(str(word['id']), word['word'])
        practice_mode = definition.get('practice_mode', 'guided_vocabulary')
        allow_scramble = practice_mode == 'guided_vocabulary' and all(
            word['word'].isalpha() and len(word['word']) >= 2 and len(set(word['word'].lower())) > 1
            for word in lesson_words
        )
        lessons.append({
            **definition, 'number': number, 'collection_id': source['id'],
            'words': lesson_words, 'practice_mode': practice_mode, 'allow_scramble': allow_scramble,
            'questions': [{**question, 'prompt': question_clarifications.get(
                words[question['word_id']]['word'], question['prompt'])} for question in questions],
        })
    ordered_ids = [lesson_id for group in source['sets'] for lesson_id in group['lesson_ids']]
    if ordered_ids != lesson_ids:
        raise ValueError('Lesson sets must list each lesson once, in course order.')
    lesson_lookup = {lesson['id']: lesson for lesson in lessons}
    lesson_sets = []
    for number, definition in enumerate(source['sets'], 1):
        members = [lesson_lookup[lesson_id] for lesson_id in definition['lesson_ids']]
        if len(members) != 5:
            raise ValueError('Each mixed-review set needs five lessons.')
        for lesson in members:
            lesson['set_id'] = definition['id']
            lesson['set_title'] = definition['title']
            lesson['set_number'] = number
        lesson_sets.append({
            **definition, 'description': set_descriptions.get(definition['id'], definition['description']),
            'number': number, 'lesson_count': len(members),
            'word_count': len({word['id'] for lesson in members for word in lesson['words']}),
            'first_lesson_number': members[0]['number'], 'last_lesson_number': members[-1]['number'],
        })
    placements = [word_id for lesson in lessons for word_id in lesson['word_ids']]
    if len(set(placements)) != len(placements):
        raise ValueError('A source entry must have only one primary lesson placement.')
    return {**source, 'lessons': lessons, 'sets': lesson_sets,
            'lesson_count': len(lessons), 'word_count': len(set(placements))}


def _version(path):
    metadata = path.stat()
    return metadata.st_mtime_ns, metadata.st_size


@lru_cache(maxsize=8)
def _load_file_course(course_id, lesson_path, catalog_path, lesson_version, catalog_version):
    source = json.loads(Path(lesson_path).read_text(encoding='utf-8'))
    catalog = json.loads(Path(catalog_path).read_text(encoding='utf-8'))
    if source['id'] != course_id or catalog['id'] != course_id:
        raise ValueError('A course file does not match its registered collection ID.')
    return hydrate_course(source, catalog)


def load_registered_course(course_id):
    definition = get_definition(course_id)
    if 'lessons_file' not in definition:
        return {'id': course_id, 'title': definition['title'], 'description': definition['description'],
                'lessons': [], 'sets': [], 'lesson_count': 0, 'word_count': 0}
    lesson_path = DATA_PATH / definition['lessons_file']
    catalog_path = DATA_PATH / definition['catalog_file']
    course = _load_file_course(course_id, str(lesson_path), str(catalog_path),
                               _version(lesson_path), _version(catalog_path))
    if course['lessons'] and definition['status'] != 'available':
        raise ValueError('Unpublished course content must not be exposed as live lessons.')
    if not course['lessons'] and definition['status'] == 'available':
        raise ValueError('An available course must contain published lessons.')
    return course
