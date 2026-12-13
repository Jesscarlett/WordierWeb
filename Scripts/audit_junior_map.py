"""Validate the full Junior map and regenerate its reviewable planning report.

Run python Scripts/audit_junior_map.py --check to verify without writing.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

try:
    from Scripts.audit_junior import canonical_hash
except ModuleNotFoundError:
    from audit_junior import canonical_hash


ROOT = Path(__file__).resolve().parents[1]
DATA = Path('dictionary/data')
REPORT = Path('docs/learning/junior-content-map.md')
MODES = {'guided_vocabulary', 'sentence_patterns', 'supported_context'}
ELEMENTARY_FILES = {str(DATA / filename).replace('\\', '/') for filename in (
    'elementary_words.json', 'elementary_lessons.json', 'elementary_content_map.json', 'elementary_audit_notes.json')}


def load_inputs(root=ROOT):
    return tuple(json.loads((root / DATA / name).read_text(encoding='utf-8')) for name in (
        'junior_words.json', 'junior_lessons.json', 'junior_content_map.json'))


def teaching_word_hash(word):
    return canonical_hash({key: word[key] for key in ('id', 'word', 'meaning', 'sentence')})


def validate_map(catalog, active, plan, root=ROOT):
    words = {word['id']: word for word in catalog['words']}
    if len(catalog['words']) != 600 or set(words) != set(range(1, 601)):
        raise ValueError('Junior must retain exactly its 600 source IDs.')
    label_hash = canonical_hash({str(word['id']): word['word'] for word in catalog['words']})
    if label_hash != plan['source_word_map_sha256'] or label_hash != catalog['source']['word_map_sha256']:
        raise ValueError('A Junior source label or its provenance changed.')
    if (plan['collection_id'] != 'junior' or active['id'] != 'junior' or catalog['id'] != 'junior' or
            plan['target_lesson_count'] != 120 or plan['target_set_count'] != 24 or plan['source_word_count'] != 600):
        raise ValueError('Junior map metadata does not match its course or targets.')
    lessons, groups = plan['lessons'], plan['sets']
    if len(lessons) != 120 or len(groups) != 24:
        raise ValueError('The Junior map must have 120 lessons and 24 sets.')
    if [lesson['number'] for lesson in lessons] != list(range(1, 121)):
        raise ValueError('Junior lesson numbers must be consecutive and ordered.')
    if [group['number'] for group in groups] != list(range(1, 25)):
        raise ValueError('Junior set numbers must be consecutive and ordered.')
    lesson_ids = [lesson['id'] for lesson in lessons]
    if len(set(lesson_ids)) != 120 or len({group['id'] for group in groups}) != 24:
        raise ValueError('Junior lesson and set IDs must be unique.')
    if any(len(lesson['word_ids']) != 5 for lesson in lessons):
        raise ValueError('Every Junior lesson must have five primary words.')
    placements = [word_id for lesson in lessons for word_id in lesson['word_ids']]
    if Counter(placements) != Counter(words.keys()):
        raise ValueError('Every Junior entry must be mapped exactly once.')
    if any(len(group['lesson_ids']) != 5 for group in groups):
        raise ValueError('Each Junior set must contain five lessons.')
    if [lesson_id for group in groups for lesson_id in group['lesson_ids']] != lesson_ids:
        raise ValueError('Junior sets must cover the lesson order exactly once.')
    lookup = {lesson['id']: lesson for lesson in lessons}
    for group in groups:
        if any(lookup[lesson_id]['set_id'] != group['id'] for lesson_id in group['lesson_ids']):
            raise ValueError('Junior set membership disagrees with the map.')
    for lesson in lessons:
        if lesson['teaching_mode'] not in MODES:
            raise ValueError('A Junior lesson has an unsupported teaching mode.')
        if lesson['status'] not in ('active', 'planned'):
            raise ValueError('A Junior lesson has an invalid publication status.')
        if lesson['teaching_mode'] == 'supported_context' and not lesson.get('authoring_requirement'):
            raise ValueError('A supported topic needs an explicit reading requirement.')
    count = len(active['lessons'])
    if count != len(active['sets']) * 5 or not 0 < count <= 120:
        raise ValueError('Publish only complete five-lesson Junior sets.')
    if [lesson['id'] for lesson in active['lessons']] != lesson_ids[:count]:
        raise ValueError('The active Junior lessons must follow their reserved map order.')
    if [group['id'] for group in active['sets']] != [group['id'] for group in groups[:len(active['sets'])]]:
        raise ValueError('The active Junior sets do not match the map order.')
    for index, group in enumerate(groups):
        if group['status'] != ('active' if index < len(active['sets']) else 'planned'):
            raise ValueError('Junior set publication status disagrees with live content.')
        if index < len(active['sets']) and group['lesson_ids'] != active['sets'][index]['lesson_ids']:
            raise ValueError('An active Junior set has different lessons from its map.')
    for index, slot in enumerate(lessons):
        if slot['status'] != ('active' if index < count else 'planned'):
            raise ValueError('Junior lesson publication status disagrees with live content.')
        if index >= count:
            continue
        lesson = active['lessons'][index]
        if (lesson['word_ids'] != slot['word_ids'] or lesson['title'] != slot['title'] or
                lesson['revision'] != slot['source_revision'] or canonical_hash(lesson) != slot['source_definition_sha256']):
            raise ValueError('An active Junior lesson changed without a map and compatibility decision.')
        if lesson.get('practice_mode', 'guided_vocabulary') != slot['teaching_mode']:
            raise ValueError('The live and mapped Junior practice modes differ.')
        ids = set(lesson['word_ids'])
        if len(lesson['questions']) != 5 or {q['word_id'] for q in lesson['questions']} != ids:
            raise ValueError('Every active Junior word needs exactly one question.')
        for question in lesson['questions']:
            options = question['option_ids']
            if (len(options) != 3 or len(set(options)) != 3 or not set(options).issubset(ids) or
                    question['word_id'] not in options or not question['prompt'].strip() or not question['feedback'].strip()):
                raise ValueError('An active Junior question is incomplete or has invalid choices.')
            if 'option_labels' in question and (set(question['option_labels']) != {str(option) for option in options} or
                                               not all(label.strip() for label in question['option_labels'].values())):
                raise ValueError('Junior meaning choices must label each displayed option.')
        if any(not words[word_id]['meaning'].strip() or not words[word_id]['sentence'].strip() for word_id in ids):
            raise ValueError('Every active Junior word needs a meaning and example.')
        if slot['teaching_mode'] == 'supported_context' and not lesson.get('reading', {}).get('text', '').strip():
            raise ValueError('Publish a supporting reading with each context lesson.')
    if active.get('planned_lesson_count') != 120 or active.get('planned_set_count') != 24:
        raise ValueError('The live course must show the full Junior plan size accurately.')
    baseline = plan['preservation_baseline']
    if baseline['lesson_ids'] != lesson_ids[:5]:
        raise ValueError('The original Junior set identity changed.')
    original_word_ids = {str(word_id) for lesson in lessons[:5] for word_id in lesson['word_ids']}
    if set(baseline['word_hashes']) != original_word_ids:
        raise ValueError('The original Junior word preservation snapshot is incomplete.')
    for lesson in active['lessons'][:5]:
        if baseline['lesson_hashes'].get(lesson['id']) != canonical_hash(lesson):
            raise ValueError('A preserved Junior lesson definition changed.')
    for key, expected in baseline['word_hashes'].items():
        if teaching_word_hash(words[int(key)]) != expected:
            raise ValueError('A preserved Junior word meaning or example changed.')
    if set(plan['preserved_elementary_sources']) != ELEMENTARY_FILES:
        raise ValueError('The Elementary preservation snapshot is incomplete.')
    for relative, expected in plan['preserved_elementary_sources'].items():
        if hashlib.sha256((root / relative).read_bytes()).hexdigest() != expected:
            raise ValueError('An Elementary source file changed: ' + relative)
    return {'mapped_words': 600, 'mapped_lessons': 120, 'mapped_sets': 24,
            'active_lessons': count, 'active_words': count * 5,
            'planned_lessons': 120 - count, 'planned_words': 600 - count * 5}


def report(catalog, active, plan, summary):
    words = {word['id']: word for word in catalog['words']}
    lines = ['# Junior: full 120-lesson content map', '',
             f"{summary['active_lessons']} lessons / {summary['active_words']} words are published in {len(active['sets'])} sets. {summary['planned_lessons']} lessons remain unpublished.", '',
             '## Course structure', '',
             'The map assigns all 600 source entries once across 120 five-word lessons in 24 sets. The original source IDs and labels stay stable. Sets move from learning and daily situations into wider reading, sentence patterns and forms. This is an editorial sequence, not a validated age or reading-level scale.', '',
             'The shared player supports a ten-question mixed review after each published five-lesson set, a course-specific tricky-word list and course-specific backup. No later set is exposed as an empty lesson or included in a current review.', '',
             '## First set: Learning and clear ideas', '',
             'The first 25 words have authored meanings, examples, questions and feedback. Scenario questions avoid relying on a grammatical gap alone. Lesson 5 explicitly distinguishes meanings in sentences, including true versus truth; it uses meaning choices and no letter scramble.', '',
             'Applied fixes model teach as a verb and detail as a literal small part. The true/TRUE source-key correction is retained. Later lessons model await without an extra for and justice as a noun. Original examples remain in provenance fields and the change ledger.', '',
             '## Complete map', '']
    for group in plan['sets']:
        members = [lesson for lesson in plan['lessons'] if lesson['set_id'] == group['id']]
        lines += [f"### Set {group['number']}: {group['title']} (lessons {members[0]['number']}-{members[-1]['number']})", '',
                  '| Lesson | ID | Title | Primary words / source IDs | Mode | Status |', '|---|---|---|---|---|---|']
        for lesson in members:
            labels = ', '.join(f"{words[word_id]['word']} ({word_id})" for word_id in lesson['word_ids'])
            lines.append(f"| {lesson['number']} | `{lesson['id']}` | {lesson['title']} | {labels} | {lesson['teaching_mode']} | {lesson['status']} |")
        lines.append('')
    lines += ['## Sense and authoring decisions', '',
              'The table records the published teaching senses and context decisions. Later additions preserve the first set. Australian display spellings retain their original source IDs and labels; meaning practice avoids teaching the legacy spelling in a letter scramble.', '',
              '| Lesson | Source ID | Word | Decision |', '|---|---|---|---|']
    for lesson in plan['lessons']:
        for key, note in lesson['sense_notes'].items():
            lines.append(f"| {lesson['number']} | {key} | {words[int(key)]['word']} | {note} |")
    lines += ['', '## Publication and preservation', '',
              '- Publish complete sets, following the reserved IDs and order. Planned lessons carry no placeholder scores or completion state.',
              '- Context lessons need a short reading and suitable examples before they become active. Sentence patterns and contractions must not be forced into a letter-only scramble.',
              '- Some entries overlap with Elementary or Stage 2. Keep each course\'s progress independent and teach the chosen sense; do not mark overlapping labels complete automatically.',
              '- The source does not contain every weekday or month. These calendar groups illustrate the listed words rather than claiming complete calendar coverage.',
              '- The preservation baseline pins the first Junior set and all four Elementary source files. Extending the course must retain old lesson IDs, revisions, answer choices, meanings and saved-result interpretation.', '',
              'Run `python Scripts/audit_junior_map.py --check` and `python Scripts/audit_junior.py --check` together. The first checks complete placement, publication boundaries and preservation; the second checks source provenance and recorded editorial changes.', '']
    return '\n'.join(lines)


def generate(root=ROOT):
    catalog, active, plan = load_inputs(root)
    summary = validate_map(catalog, active, plan, root)
    return report(catalog, active, plan, summary), summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    content, summary = generate()
    if args.check:
        if not (ROOT / REPORT).exists() or (ROOT / REPORT).read_text(encoding='utf-8') != content:
            raise SystemExit('Junior content-map report is missing or stale.')
    else:
        (ROOT / REPORT).write_text(content, encoding='utf-8')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
