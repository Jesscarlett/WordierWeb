"""Shared Learn views with backwards-compatible Elementary entry points."""

import json
import random
from functools import lru_cache
from pathlib import Path

from django.http import Http404
from django.shortcuts import render
from django.urls import reverse

from .elementary import elementary_catalog_version, get_elementary_catalog
from .courses import COURSE_REGISTRY, get_definition, hydrate_course, load_registered_course


COURSE_PATH = Path(__file__).parent / 'data' / 'elementary_lessons.json'

# Presentation copy can improve without changing lesson definitions, revisions
# or the source-word records pinned for saved-progress compatibility.
SET_DESCRIPTIONS = {
    'feelings-and-experiences': 'Describe feelings, kind behaviour, difficulties and everyday experiences.',
    'journeys-and-community': 'Follow journeys and routes, then explore work and community decisions.',
    'shopping-and-information': 'Talk about purchases, money, messages, information and parts of a whole.',
    'numbers-and-amounts': 'Count, compare quantities and describe groups, choices and differences.',
    'everyday-details-and-actions': 'Describe colours, rooms, actions and movement.',
    'people-events-and-choices': 'Talk about life, conversations, choices, comparisons and plans.',
    'wider-reading-and-supported-topics': 'Explore science words and read challenging topics with clear context.',
    'context-actions-and-measurement': 'Practise measurements, caring for living things, sports and explanations.',
    'people-and-sentence-building': 'Build sentences about people, actions, possession and things.',
    'joining-ideas-and-verb-phrases': 'Join ideas and express reasons, possibilities and actions.',
    'position-and-questions': 'Describe positions and movement, then ask about people and things.',
    'short-forms-and-conversation': 'Read short forms, choose replies and practise questions and descriptions.',
}
QUESTION_CLARIFICATIONS = {
    'field': 'The specific word for open land used to grow crops or play outdoor sports is ____.',
    'such': 'Choose the word that emphasises how tall the tree is: It is ____ a tall tree!',
}


def get_elementary_course():
    metadata = COURSE_PATH.stat()
    return _load_elementary_course(
        (metadata.st_mtime_ns, metadata.st_size), elementary_catalog_version()
    )


@lru_cache(maxsize=1)
def _load_elementary_course(course_version, catalog_version):
    with COURSE_PATH.open(encoding='utf-8') as course_file:
        source = json.load(course_file)
    return hydrate_course(source, get_elementary_catalog(),
                          set_descriptions=SET_DESCRIPTIONS,
                          question_clarifications=QUESTION_CLARIFICATIONS)


def get_course(course_id):
    get_definition(course_id)
    return get_elementary_course() if course_id == 'elementary' else load_registered_course(course_id)


def _course_url(course_id, page='course', **kwargs):
    if course_id == 'elementary':
        return reverse('elementary_' + page, kwargs=kwargs)
    return reverse('learn_' + page, kwargs={'course_id': course_id, **kwargs})


def _course_context(course):
    definition = get_definition(course['id'])
    library_url = reverse(definition['library_route'])
    if definition.get('library_fragment'):
        library_url += '#' + definition['library_fragment']
    return {
        **definition, **course, 'url': _course_url(course['id']),
        'review_url': _course_url(course['id'], 'review'),
        'progress_url': _course_url(course['id'], 'progress'),
        'library_url': library_url, 'ready': bool(course['lessons']),
    }


def _lesson_context(lesson, following=None):
    course_id = lesson['collection_id']
    return {
        **lesson,
        'url': _course_url(course_id, 'lesson', lesson_id=lesson['id']),
        'scramble_url': _course_url(course_id, 'lesson_scramble', lesson_id=lesson['id']) if lesson['allow_scramble'] else None,
        'next_lesson': {
            'title': following['title'], 'number': following['number'],
            'url': _course_url(course_id, 'lesson', lesson_id=following['id']),
        } if following else None,
    }


def learn_home(request):
    cards = [_course_context(get_course(course_id)) for course_id in COURSE_REGISTRY]
    return render(request, 'learn/index.html', {
        'courses': [course for course in cards if course.get('learning_group') != 'writing'],
        'writing_courses': [course for course in cards if course.get('learning_group') == 'writing'],
    })


def course_page(request, course_id):
    course = get_course(course_id)
    if not course['lessons']:
        return render(request, 'learn/course_preparing.html', {'course': _course_context(course)})
    lessons = [
        _lesson_context(lesson, course['lessons'][index + 1] if index + 1 < course['lesson_count'] else None)
        for index, lesson in enumerate(course['lessons'])
    ]
    lookup = {lesson['id']: lesson for lesson in lessons}
    groups = [{**group, 'lessons': [lookup[lesson_id] for lesson_id in group['lesson_ids']],
               'review_url': _course_url(course_id, 'set_review', set_id=group['id'])}
              for group in course['sets']]
    return render(request, 'learn/elementary_course.html', {
        'course': _course_context(course), 'lessons': lessons, 'lesson_sets': groups,
    })


def _available_course(course_id):
    course = get_course(course_id)
    if not course['lessons']:
        raise Http404('Lessons for this course have not been published yet.')
    return course


def _find_lesson(course_id, lesson_id):
    course = _available_course(course_id)
    index = next((index for index, lesson in enumerate(course['lessons']) if lesson['id'] == lesson_id), None)
    if index is None:
        raise Http404('This lesson could not be found.')
    following = course['lessons'][index + 1] if index + 1 < course['lesson_count'] else None
    return course, _lesson_context(course['lessons'][index], following)


def _find_elementary_lesson(lesson_id):
    return _find_lesson('elementary', lesson_id)


def course_review(request, course_id):
    course = _available_course(course_id)
    return render(request, 'learn/elementary_review.html', {
        'course': _course_context(course), 'lessons': [_lesson_context(lesson) for lesson in course['lessons']],
    })


def course_progress(request, course_id):
    course = _available_course(course_id)
    return render(request, 'learn/progress.html', {'course': _course_context(course), 'lessons': course['lessons']})


def course_set_review(request, course_id, set_id):
    course = _available_course(course_id)
    group = next((group for group in course['sets'] if group['id'] == set_id), None)
    if group is None:
        raise Http404('This lesson set could not be found.')
    lessons = [_lesson_context(lesson) for lesson in course['lessons'] if lesson['set_id'] == set_id]
    return render(request, 'learn/set_review.html', {
        'course': _course_context(course), 'group': {**group, 'collection_id': course_id}, 'lessons': lessons,
    })


def course_lesson(request, course_id, lesson_id):
    course, lesson = _find_lesson(course_id, lesson_id)
    return render(request, 'learn/lesson.html', {'course': _course_context(course), 'lesson': lesson})


# Preserve existing route names and call signatures, including bookmarked URLs.
def elementary_course(request):
    return course_page(request, 'elementary')


def elementary_review(request):
    return course_review(request, 'elementary')


def elementary_progress(request):
    return course_progress(request, 'elementary')


def elementary_set_review(request, set_id):
    return course_set_review(request, 'elementary', set_id)


def elementary_lesson(request, lesson_id):
    return course_lesson(request, 'elementary', lesson_id)


def elementary_lesson_scramble(request, lesson_id):
    return course_lesson_scramble(request, 'elementary', lesson_id)


def course_lesson_scramble(request, course_id, lesson_id):
    course, lesson = _find_lesson(course_id, lesson_id)
    if not lesson['allow_scramble']:
        raise Http404('This lesson uses phrases and context instead of a letter scramble.')
    try:
        position = int(request.GET.get('word', '1'))
    except (TypeError, ValueError):
        raise Http404('This practice word could not be found.')
    if not 1 <= position <= len(lesson['words']):
        raise Http404('This practice word could not be found.')

    word = lesson['words'][position - 1]
    letters = list(word['word'])
    random.shuffle(letters)
    if ''.join(letters) == word['word']:
        # Avoid an unchanged shuffle without an unbounded retry loop.
        letters = letters[1:] + letters[:1]

    return render(request, 'fivehundredgame.html', {
        'course': _course_context(course),
        'lesson': lesson,
        'scramble_position': position,
        'scramble_total': len(lesson['words']),
        'scramble_meaning': word['meaning'],
        'scramble_next_url': f"{lesson['scramble_url']}?word={position + 1}#500-words"
        if position < len(lesson['words']) else None,
        'scramble_restart_url': lesson['scramble_url'] + '#500-words',
        'fh_keyword': word['word'],
        'fh_gameword': '  '.join(letters),
        'fh_keysentence': word['sentence'],
        'fh_word_cell': '__ ' * len(word['word']),
        'wrong_guess': '',
    })
