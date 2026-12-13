"""Validate the full Stage 2 map, published set prefix and preservation baseline."""

import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path

try:
    from Scripts.audit_stage2 import (ROOT, CATALOG, NOTES, MAP, DISPLAY_LABELS,
                                     canonical_hash, extract_source, read_json, validate_catalog, validate_notes,
                                     load_publication, includes)
except ModuleNotFoundError:
    from audit_stage2 import (ROOT, CATALOG, NOTES, MAP, DISPLAY_LABELS,
                             canonical_hash, extract_source, read_json, validate_catalog, validate_notes,
                             load_publication, includes)

REPORT = Path('docs/learning/stage2-content-map.md')
MODES = {'guided_vocabulary', 'sentence_patterns', 'supported_context'}


def preserved_paths(root=ROOT):
    paths = list((root / 'dictionary/data').glob('elementary*.json'))
    paths += list((root / 'dictionary/data').glob('junior*.json'))
    paths += [p for p in (root / 'static/learn').glob('*') if p.is_file()]
    paths += [root / name for name in ('static/700words.json', 'dictionary/courses.py',
                                      'dictionary/learning.py', 'dictionary/urls.py', 'dictionary/views.py',
                                      'dictionary/templates/learn/index.html')]
    return sorted({p.relative_to(root).as_posix() for p in paths})


def validate_map(catalog, notes, plan, root=ROOT):
    validate_catalog(catalog, extract_source(root))
    validate_notes(notes, catalog)
    active, teaching, authoring = load_publication(root)
    count = len(active['lessons'])
    expected_status = 'complete' if count == 140 else 'partially_published' if count else 'planned'
    if (plan.get('collection_id') != 'stage-2' or plan.get('status') != expected_status or
            plan.get('target_lesson_count') != 140 or plan.get('target_set_count') != 28 or
            plan.get('source_word_count') != 700 or plan.get('published_lesson_count') != count):
        raise ValueError('Stage 2 publication counts and the 700-word, 140-lesson map must agree.')
    if count > 140 or count % 5 or len(active['sets']) * 5 != count:
        raise ValueError('Publish only complete five-lesson Stage 2 sets.')
    if (plan['source_sha256'] != catalog['source']['sha256'] or
            plan['source_word_labels_sha256'] != canonical_hash({str(w['id']): w['word'] for w in catalog['words']})):
        raise ValueError('The map source identity changed.')
    lessons, groups = plan['lessons'], plan['sets']
    if len(lessons) != 140 or len(groups) != 28:
        raise ValueError('The Stage 2 map needs exactly 140 lessons and 28 sets.')
    if [l['number'] for l in lessons] != list(range(1, 141)) or [s['number'] for s in groups] != list(range(1, 29)):
        raise ValueError('Lesson and set numbers must be consecutive and ordered.')
    ids = [l['id'] for l in lessons]
    if len(set(ids)) != 140 or len({g['id'] for g in groups}) != 28:
        raise ValueError('Reserved lesson and set IDs must be unique.')
    if any(len(l['word_ids']) != 5 or len(set(l['word_ids'])) != 5 or
           any(type(i) is not int for i in l['word_ids']) for l in lessons):
        raise ValueError('Each planned lesson needs five distinct words.')
    if Counter(i for l in lessons for i in l['word_ids']) != Counter(range(1, 701)):
        raise ValueError('Map each Stage 2 source entry exactly once.')
    if any(len(g['lesson_ids']) != 5 for g in groups) or [i for g in groups for i in g['lesson_ids']] != ids:
        raise ValueError('Sets must cover the lesson order exactly once in groups of five.')
    group_lookup = {g['id']: g for g in groups}
    words = {w['id']: w for w in catalog['words']}
    notes_by_id = {n['id']: n for n in notes['notes']}
    earlier_words = [w for course in ('elementary', 'junior')
                     for w in read_json(root / f'dictionary/data/{course}_words.json')['words']]
    if [l['id'] for l in active['lessons']] != ids[:count] or [g['id'] for g in active['sets']] != [g['id'] for g in groups[:count // 5]]:
        raise ValueError('Publish only the reserved Stage 2 prefix in order.')
    for index, group in enumerate(groups):
        if group['status'] != ('active' if index < count // 5 else 'planned') or not group['description'].strip():
            raise ValueError('Set publication status must match the live prefix.')
        if index < count // 5 and active['sets'][index]['lesson_ids'] != group['lesson_ids']:
            raise ValueError('Live set membership differs from the map.')
    for lesson in lessons:
        group = group_lookup.get(lesson['set_id'])
        if not group or lesson['id'] not in group['lesson_ids']:
            raise ValueError('Lesson and set membership disagree.')
        is_active = lesson['number'] <= count
        if (lesson['status'] != ('active' if is_active else 'planned') or
                any(k in lesson for k in ('questions', 'revision')) or (not is_active and 'source_revision' in lesson)):
            raise ValueError('Map publication status must match the live prefix, without placeholder lesson content.')
        if lesson['teaching_mode'] not in MODES:
            raise ValueError('Unknown teaching mode.')
        if (set(lesson['sense_plan']) != {str(i) for i in lesson['word_ids']} or
                not all(isinstance(s, str) and s.strip() for s in lesson['sense_plan'].values())):
            raise ValueError('Every planned word needs an explicit chosen sense.')
        expected_displays = {str(i): DISPLAY_LABELS[words[i]['word']] for i in lesson['word_ids']
                             if words[i]['word'] in DISPLAY_LABELS}
        if lesson['proposed_word_labels'] != expected_displays:
            raise ValueError('Planned display labels must retain their source ID and spelling decision.')
        if expected_displays and lesson['teaching_mode'] == 'guided_vocabulary':
            raise ValueError('Changed-spelling and phrase targets must not use a legacy letter scramble.')
        expected_notes = {n['id'] for n in notes['notes'] if n['word_id'] in lesson['word_ids']}
        if set(lesson['audit_note_ids']) != expected_notes or any(n not in notes_by_id for n in lesson['audit_note_ids']):
            raise ValueError('Every relevant audit proposal must be linked to its lesson.')
        expected_overlaps = {str(i) for i in lesson['word_ids'] if any(
            other['word'].casefold() == words[i]['word'].casefold() for other in earlier_words)}
        if (set(lesson['overlap_decisions']) != expected_overlaps or
                not all(isinstance(s, str) and s.strip() for s in lesson['overlap_decisions'].values())):
            raise ValueError('Every cross-course overlap needs a teaching and preservation decision.')
        for i in lesson['word_ids']:
            if lesson['sense_plan'][str(i)] != next((n['proposed_meaning'] for n in notes['notes'] if n['word_id'] == i), words[i]['meaning']):
                raise ValueError('The planned sense disagrees with the audit decision.')
        if not lesson.get('authoring_requirement', '').strip() or not lesson.get('assessment_requirements'):
            raise ValueError('Every lesson needs authoring and assessment requirements.')
        if lesson['teaching_mode'] == 'supported_context' and not lesson.get('reading_brief', '').strip():
            raise ValueError('Context lessons need an explicit supporting-reading brief.')
        if lesson.get('confusable_groups') and lesson['teaching_mode'] == 'guided_vocabulary':
            raise ValueError('Confusable groups need contextual meaning choices.')
    # The snapshot covers content and runtime/storage code, not browser storage.
    if set(plan['preserved_files']) != set(preserved_paths(root)):
        raise ValueError('The published-course preservation snapshot is incomplete.')
    for relative, expected in plan['preserved_files'].items():
        if hashlib.sha256((root / relative).read_bytes()).hexdigest() != expected:
            raise ValueError('A protected existing file changed: ' + relative)
    tree = ast.parse((root / 'dictionary/courses.py').read_text(encoding='utf-8'))
    registry = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == 'COURSE_REGISTRY' for t in node.targets))
    if registry['stage-2']['status'] != 'planned' or registry['stage-2'].get('lessons_file'):
        if (not count or registry['stage-2']['status'] != 'available' or
                registry['stage-2'].get('lessons_file') != 'stage2_lessons.json' or
                registry['stage-2'].get('catalog_file') != 'stage2_teaching_words.json'):
            raise ValueError('Stage 2 registry and publication files disagree.')
    elif count:
        raise ValueError('Published Stage 2 lessons must be registered as available.')
    if count:
        if {key: registry[key] for key in ('elementary', 'junior')} != plan['existing_course_definitions']:
            raise ValueError('An existing course definition changed.')
        expected_changes = {'dictionary/courses.py', 'dictionary/templates/learn/index.html'}
        if set(plan['publication_changes']) != expected_changes:
            raise ValueError('Only the recorded Stage 2 registration and chooser changes are allowed.')
        for relative, decision in plan['publication_changes'].items():
            if decision['after_sha256'] != plan['preserved_files'][relative] or not decision['reason'].strip():
                raise ValueError('A publication compatibility decision is missing or stale.')
        validate_publication(catalog, notes, plan, active, teaching, authoring)
    return {'mapped_words': 700, 'mapped_lessons': 140, 'mapped_sets': 28,
            'published_lessons': count, 'planned_lessons': 140 - count,
            'protected_files': len(plan['preserved_files']),
            'teaching_modes': dict(Counter(l['teaching_mode'] for l in lessons))}


def validate_publication(catalog, notes, plan, active, teaching, authoring):
    if active.get('id') != 'stage-2' or teaching.get('id') != 'stage-2' or authoring.get('collection_id') != 'stage-2':
        raise ValueError('Published files must belong to Stage 2.')
    if active.get('planned_lesson_count') != 140 or active.get('planned_set_count') != 28:
        raise ValueError('Published metadata must show the full reserved course size.')
    if teaching.get('source') != catalog['source'] or teaching.get('source_catalog_sha256') != canonical_hash(catalog):
        raise ValueError('Teaching catalogue provenance changed.')
    source = {w['id']: w for w in catalog['words']}
    words = {w['id']: w for w in teaching['words']}
    ledger = {n['word_id']: n for n in authoring['notes']}
    ids = {i for l in active['lessons'] for i in l['word_ids']}
    if (set(words) != ids or len(words) != len(teaching['words']) or set(ledger) != ids or
            len(ledger) != len(authoring['notes'])):
        raise ValueError('Every published word needs exactly one authored record and ledger entry.')
    for i, word in words.items():
        original = source[i]
        note = ledger[i]
        fixes = {n['id'] for n in notes['notes'] if n['word_id'] == i}
        if (word['word'] != original['word'] or word.get('source_meaning') != original['meaning'] or
                word.get('source_sentence') != original['sentence'] or not word['meaning'].strip() or
                not word['sentence'].strip() or
                not includes(word['sentence'], DISPLAY_LABELS.get(word['word'], word['word']))):
            raise ValueError('An authored word lost its source identity, provenance or matching example.')
        if (note.get('status') != 'applied' or any(note.get(k) != word[k] for k in
                ('word', 'meaning', 'sentence', 'source_meaning', 'source_sentence')) or
                set(note.get('applied_audit_note_ids', [])) != fixes or not note.get('reason', '').strip()):
            raise ValueError('The applied authoring ledger does not match a published word or its audit fixes.')
    for slot, lesson in zip(plan['lessons'], active['lessons']):
        if lesson.get('word_labels', {}) != slot['proposed_word_labels']:
            raise ValueError('Published display labels must match the reserved spelling decisions.')
        if (lesson['id'] != slot['id'] or lesson['title'] != slot['title'] or lesson['word_ids'] != slot['word_ids'] or
                lesson['revision'] != slot['source_revision'] or canonical_hash(lesson) != slot['source_definition_sha256'] or
                lesson.get('practice_mode', 'guided_vocabulary') != slot['teaching_mode']):
            raise ValueError('A published lesson changed without a map compatibility decision.')
        questions = lesson['questions']
        if len(questions) != 5 or {q['word_id'] for q in questions} != set(lesson['word_ids']):
            raise ValueError('Each published word needs exactly one complete question.')
        for q in questions:
            options, labels = q['option_ids'], q.get('option_labels', {})
            if (len(options) != 3 or len(set(options)) != 3 or q['word_id'] not in options or
                    not set(options).issubset(lesson['word_ids']) or set(labels) != {str(i) for i in options} or
                    len(set(labels.values())) != 3 or not all(str(s).strip() for s in labels.values()) or
                    not q['prompt'].strip() or not q['feedback'].strip()):
                raise ValueError('Meaning questions need three distinct labelled choices and feedback.')
        if lesson.get('practice_mode') == 'supported_context' and not lesson.get('reading', {}).get('text', '').strip():
            raise ValueError('Context lessons need their supporting reading before publication.')
    baseline = plan['preservation_baseline']
    first = active['lessons'][:5]
    if (baseline['lesson_ids'] != [l['id'] for l in first] or
            baseline['lesson_hashes'] != {l['id']: canonical_hash(l) for l in first} or
            baseline['word_hashes'] != {str(i): canonical_hash(words[i]) for l in first for i in l['word_ids']}):
        raise ValueError('The original Stage 2 set preservation baseline changed.')
    later_sets = plan.get('set_preservation_baselines', {})
    if set(later_sets) != {g['id'] for g in active['sets'][1:]}:
        raise ValueError('Every later published set needs its own preservation baseline.')
    for group in active['sets'][1:]:
        members = [l for l in active['lessons'] if l['id'] in group['lesson_ids']]
        expected = {'lesson_hashes': {l['id']: canonical_hash(l) for l in members},
                    'word_hashes': {str(i): canonical_hash(words[i]) for l in members for i in l['word_ids']}}
        if later_sets[group['id']] != expected:
            raise ValueError('A published Stage 2 set preservation baseline changed.')


def report(catalog, notes, plan, summary):
    words = {w['id']: w for w in catalog['words']}
    lines = ['# Stage 2 full 140 lesson content map', '',
             f"700 source entries, 140 five-word lessons and 28 five-lesson sets are mapped. {summary['published_lessons']} lessons are published; {summary['planned_lessons']} remain planned. Published definitions live in a separate lesson file.", '',
             '## Course arrangement', '',
             'Begin with inquiry, language and reading; expand into art, relationships and precise description; then use subject readings in nature, science, mathematics, technology, travel, health and public life. The last sets practise transfer across contexts. This is an editorial arrangement, not a validated school-year or proficiency scale. Some sets deliberately teach related word families; do not turn them into ambiguous synonym quizzes.', '',
             'Every source ID appears once as a primary target. Earlier words can recur as supporting vocabulary or contrasts without a second primary placement. Repeated labels from Elementary and Junior remain separate course entries; a different sense or a new application gives them a purpose in Stage 2.', '',
             'The 28 sets are thematic Learn sets. They do not copy the older library\'s 28 consecutive-ID modules. Existing library URLs and ordering stay intact.', '',
             '## Sets and publication status', '']
    for group in plan['sets']:
        members = [l for l in plan['lessons'] if l['set_id'] == group['id']]
        lines += [f"### Set {group['number']}: {group['title']} (lessons {members[0]['number']}-{members[-1]['number']})", '',
                  group['description'], '', '| Lesson | Reserved ID | Title | Primary targets and source IDs | Mode | Status |', '|---|---|---|---|---|---|']
        for lesson in members:
            labels = ', '.join(f"{DISPLAY_LABELS.get(words[i]['word'], words[i]['word'])} ({i})" for i in lesson['word_ids'])
            lines.append(f"| {lesson['number']} | `{lesson['id']}` | {lesson['title']} | {labels} | {lesson['teaching_mode']} | {lesson['status']} |")
        lines.append('')
    lines += ['## Sense and assessment briefs', '',
              'Source meanings remain untouched in the offline catalogue. The senses below guide authoring; published lessons use plain-language explanations in the teaching catalogue. Unpublished entries still need complete teaching content. Applied fixes and pending proposals are distinguished in [the word audit](stage2-word-audit.md).', '']
    for lesson in plan['lessons']:
        lines += [f"### Lesson {lesson['number']}: {lesson['title']}", '',
                  '| Source ID | Target | Chosen teaching sense |', '|---|---|---|']
        for i in lesson['word_ids']:
            label = DISPLAY_LABELS.get(words[i]['word'], words[i]['word'])
            lines.append(f"| {i} | {label} | {lesson['sense_plan'][str(i)]} |")
        lines += ['', 'Authoring: ' + lesson['authoring_requirement']]
        if lesson.get('reading_brief'):
            lines.append('Reading: ' + lesson['reading_brief'])
        if lesson['confusable_groups']:
            lines.append('Contrast carefully: ' + '; '.join(', '.join(group) for group in lesson['confusable_groups']) + '. Use contextual interpretations with one best answer; do not oppose interchangeable synonyms.')
        for key, decision in lesson['overlap_decisions'].items():
            lines.append(f"Overlap, {words[int(key)]['word']}: {decision}")
        if lesson['audit_note_ids']:
            prefix = 'Applied to Learn: ' if lesson['status'] == 'active' else 'Apply before publication: '
            lines.append(prefix + ', '.join(lesson['audit_note_ids']) + '.')
        lines.append('')
    lines += ['## Completion criteria for later authoring', '',
              '- Publish only complete sets after their meanings, examples, readings, questions and feedback are ready. Only the active prefix is included in reviews and backups.',
              '- Keep the five-word, five-question lesson flow and ten-question mixed review. Each question needs one best answer and three labelled choices within its lesson; assess the chosen sense, not a grammatical gap that several words fit.',
              '- Grammar, word-family, phrase and changed-spelling lessons need contextual meaning practice. No letter-only scramble for spaces, hyphens or a different legacy spelling.',
              '- Use fictional, neutral readings for health, law, civic and financial topics; teach vocabulary without personal advice, procedural instructions or universal claims about local rules.',
              '- Published sets reuse the course-specific tricky-word and backup engines. Do not transfer existing scores across overlapping labels.',
              '- Keep Elementary and Junior IDs, revisions, questions, source files and storage code unchanged. The map pins their hashes. The two recorded publication changes register Stage 2 and update the chooser introduction; existing course definitions are separately pinned.', '',
              '## Verification', '',
              f"The map validates all 700 placements, 140 unique lesson IDs, 28 unique set IDs, explicit senses for every word and {summary['protected_files']} preserved files. Both audits are reproducible without writing: `python Scripts/audit_stage2.py --check` and `python Scripts/audit_stage2_map.py --check`.", '']
    return '\n'.join(lines)


def generate(root=ROOT):
    catalog, notes, plan = (read_json(root / path) for path in (CATALOG, NOTES, MAP))
    summary = validate_map(catalog, notes, plan, root)
    return report(catalog, notes, plan, summary), summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    content, summary = generate()
    if args.check:
        if not (ROOT / REPORT).exists() or (ROOT / REPORT).read_text(encoding='utf-8') != content:
            raise SystemExit('Stage 2 map report missing or stale.')
    else:
        (ROOT / REPORT).write_text(content, encoding='utf-8')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
