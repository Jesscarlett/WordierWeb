"""Validate the draft content map and generate its offline editorial report.

Run: python -B scripts/audit_elementary.py
Verify without writing: python -B scripts/audit_elementary.py --check

This script never writes the active word/lesson files or browser progress.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
DATA = Path('dictionary/data')
REPORT = Path('docs/learning/elementary-content-audit.md')
AUDIT = Path('docs/learning/elementary-word-audit.json')
SOURCE_FILES = ('elementary_words.json', 'elementary_lessons.json')


def canonical_hash(value):
    encoded = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def load_inputs(root=ROOT):
    names = ('elementary_words.json', 'elementary_lessons.json',
             'elementary_content_map.json', 'elementary_audit_notes.json')
    return tuple(json.loads((root / DATA / name).read_text(encoding='utf-8')) for name in names)


def validate_map(catalog, active, plan, notes):
    """Reject missing/duplicate placements and drift in the preserved lessons."""
    words = catalog['words']
    ids = [word['id'] for word in words]
    if len(ids) != 500 or set(ids) != set(range(1, 501)):
        raise ValueError('Expected exactly the existing 500 source IDs.')
    labels = [word['word'].casefold() for word in words]
    if len(set(labels)) != len(labels):
        raise ValueError('Source labels contain duplicates after case normalisation.')
    lessons = plan['lessons']
    groups = plan['sets']
    if len(lessons) != 100 or len(groups) != 20:
        raise ValueError('The plan must contain 100 lessons in 20 sets.')
    if [lesson['number'] for lesson in lessons] != list(range(1, 101)):
        raise ValueError('Lesson numbers must be consecutive and in order.')
    if [group['number'] for group in groups] != list(range(1, 21)):
        raise ValueError('Set numbers must be consecutive and in order.')
    lesson_ids = [lesson['id'] for lesson in lessons]
    group_ids = [group['id'] for group in groups]
    if len(set(lesson_ids)) != 100 or len(set(group_ids)) != 20:
        raise ValueError('Lesson and set IDs must be unique.')
    if any(len(lesson['word_ids']) != 5 for lesson in lessons):
        raise ValueError('Each lesson must have five primary entries.')
    placements = [word_id for lesson in lessons for word_id in lesson['word_ids']]
    if len(placements) != 500 or Counter(placements) != Counter(ids):
        raise ValueError('Every source entry must occur exactly once in the map.')
    if any(len(group['lesson_ids']) != 5 for group in groups):
        raise ValueError('Every set must contain five lessons.')
    if [lesson_id for group in groups for lesson_id in group['lesson_ids']] != lesson_ids:
        raise ValueError('Sets must cover the lesson order exactly once.')
    lookup = {lesson['id']: lesson for lesson in lessons}
    for group in groups:
        if any(lookup[lesson_id]['set_id'] != group['id'] for lesson_id in group['lesson_ids']):
            raise ValueError('Lesson set membership disagrees with the set list.')
    active_count = len(active['lessons'])
    active_set_count = len(active['sets'])
    if active_count != active_set_count * 5 or active_count != sum(lesson['status'] == 'active' for lesson in lessons):
        raise ValueError('The active course changed; refresh this audit explicitly.')
    if [group['id'] for group in groups[:active_set_count]] != [group['id'] for group in active['sets']]:
        raise ValueError('The active set IDs changed.')
    for group, source in zip(groups[:active_set_count], active['sets']):
        if group['lesson_ids'] != source['lesson_ids'] or group['status'] != 'active':
            raise ValueError('The active set order changed.')
    for number, source in enumerate(active['lessons']):
        entry = lessons[number]
        if (entry['id'] != source['id'] or entry['word_ids'] != source['word_ids'] or
                entry['source_revision'] != source['revision'] or entry['status'] != 'active' or
                entry['source_definition_sha256'] != canonical_hash(source)):
            raise ValueError('An active lesson changed; saved-progress compatibility needs review.')
        mode = source.get('practice_mode', 'guided_vocabulary')
        if mode != entry['teaching_mode']:
            raise ValueError('The active practice mode disagrees with the content map.')
        if mode == 'supported_context' and not source.get('reading', {}).get('text', '').strip():
            raise ValueError('A supported-context lesson needs a reading.')
        if mode == 'short_forms_and_contractions':
            if not source.get('word_labels', {}).get('292') or not any(
                    question['word_id'] == 292 and question.get('option_labels')
                    for question in source['questions']):
                raise ValueError('The contraction fragment needs full-form practice and a contextual label.')
        if len(source['questions']) != 5 or {q['word_id'] for q in source['questions']} != set(source['word_ids']):
            raise ValueError('Every active lesson needs one question per target.')
        for question in source['questions']:
            options = question['option_ids']
            if (len(set(options)) != 3 or len(options) != 3 or question['word_id'] not in options or
                    not set(options) <= set(source['word_ids']) or question['prompt'].count('____') != 1 or
                    not question['feedback'].strip()):
                raise ValueError('An active question has invalid choices, prompt or feedback.')
            labels = question.get('option_labels')
            if labels is not None and (set(labels) != {str(i) for i in options} or
                    not all(isinstance(label, str) and label.strip() for label in labels.values()) or
                    len(set(labels.values())) != 3):
                raise ValueError('Contextual answer labels must match the three choices exactly.')
    if any(lesson['status'] != 'planned' or lesson['authoring_status'] != 'not_authored'
           for lesson in lessons[active_count:]):
        raise ValueError('The remaining lessons must stay in planning status.')
    if any(group['status'] != 'planned' for group in groups[active_set_count:]):
        raise ValueError('The remaining sets must stay in planning status.')
    baseline = plan['preservation_baseline']
    for index, preserved in enumerate(baseline['lessons']):
        source = active['lessons'][index]
        if (source['id'] != preserved['id'] or source['revision'] != preserved['revision'] or
                source['word_ids'] != preserved['word_ids'] or canonical_hash(source) != preserved['definition_sha256']):
            raise ValueError('An originally preserved lesson changed.')
    word_lookup = {word['id']: word for word in words}
    for word_id, expected_hash in baseline['word_record_sha256'].items():
        if canonical_hash(word_lookup[int(word_id)]) != expected_hash:
            raise ValueError('An originally preserved lesson word changed.')
    for issue in notes['issues']:
        if issue['word_id'] not in ids:
            raise ValueError('An editorial note references an unknown source word.')
        if issue['priority'] not in ('must_fix', 'decision_required', 'review'):
            raise ValueError('Unknown editorial priority.')
        if not issue['detail'].strip():
            raise ValueError('An editorial note is empty.')
        if issue.get('status', 'open') not in ('open', 'resolved'):
            raise ValueError('Unknown editorial resolution status.')
        if issue.get('status') == 'resolved':
            resolution = issue.get('resolution', {})
            if not resolution.get('detail') or not resolution.get('date') or not resolution.get('previous_example'):
                raise ValueError('A resolved finding needs an explicit resolution history.')
            if resolution.get('applied_example') != word_lookup[issue['word_id']]['sentence']:
                raise ValueError('A resolved example does not match the active source.')


def source_form(word, sentence):
    target = word.casefold()
    text = sentence.casefold().replace('\u2019', "'")
    tokens = re.findall(r"[a-z]+(?:'[a-z]+)?", text)
    if target == "n't":
        return 'contraction_context' if "n't" in text else 'missing_target'
    if target in tokens:
        return 'exact_token'
    variants = {target + ending for ending in ('s', 'es', 'd', 'ed', 'ing', 'er', 'est')}
    if target.endswith('e'):
        variants.add(target[:-1] + 'ing')
    if target.endswith('y'):
        variants.update((target[:-1] + 'ies', target[:-1] + 'ied'))
    variants.update((target + target[-1] + 'ed', target + target[-1] + 'ing'))
    if any(token in variants for token in tokens):
        return 'inflected_or_derived'
    compounds = {'board': 'whiteboard', 'yard': 'backyard', 'out': 'outside'}
    if compounds.get(target) in tokens:
        return 'compound_only'
    return 'missing_target'


def build_audit(catalog, active, plan, notes):
    validate_map(catalog, active, plan, notes)
    placements = {word_id: lesson for lesson in plan['lessons'] for word_id in lesson['word_ids']}
    groups = {group['id']: group for group in plan['sets']}
    issues_by_word = defaultdict(list)
    for issue in notes['issues']:
        issues_by_word[issue['word_id']].append({
            **{key: value for key, value in issue.items() if key != 'word_id'},
            'status': issue.get('status', 'open'),
        })
    records = []
    for word in catalog['words']:
        lesson = placements[word['id']]
        group = groups[lesson['set_id']]
        issues = issues_by_word[word['id']]
        priorities = {issue['priority'] for issue in issues if issue['status'] == 'open'}
        outcome = ('needs_source_correction' if 'must_fix' in priorities else
                   'needs_authoring_decision' if 'decision_required' in priorities else
                   'review_note' if priorities else
                   'resolved' if issues else 'no_specific_source_issue_identified')
        technical_scramble = bool(re.fullmatch(r'[A-Za-z]{3,}', word['word'])) and len(set(word['word'].casefold())) > 1
        if word['word'] == "n't":
            practice = 'full_contractions_only'
        elif lesson['status'] == 'active':
            practice = ('word_choices_and_optional_scramble' if lesson['teaching_mode'] == 'guided_vocabulary' else
                        'supported_reading_and_context_choices' if lesson['teaching_mode'] == 'supported_context' else
                        'sentence_phrase_or_reply_choices')
        elif lesson['teaching_mode'] == 'guided_vocabulary' and technical_scramble:
            practice = 'candidate_for_word_scramble_after_authoring'
        else:
            practice = 'context_or_phrase_practice'
        records.append({
            'word_id': word['id'],
            'word': word['word'],
            'source_example': word['sentence'],
            'meaning_present': bool(word.get('meaning', '').strip()),
            'source_example_form': source_form(word['word'], word['sentence']),
            'legacy_scramble_included': 'scramble_order' in word,
            'letter_scramble_mechanically_suitable': technical_scramble,
            'practice_recommendation': practice,
            'placement': {
                'lesson_id': lesson['id'], 'lesson_number': lesson['number'],
                'lesson_title': lesson['title'], 'set_id': group['id'],
                'set_number': group['number'], 'set_title': group['title'],
                'status': lesson['status'], 'teaching_mode': lesson['teaching_mode'],
            },
            'editorial_outcome': outcome,
            'issues': issues,
        })
    summary = {
        'source_entries': len(records),
        'active_lessons': len(active['lessons']),
        'active_entries': sum(record['placement']['status'] == 'active' for record in records),
        'planned_lessons': sum(lesson['status'] == 'planned' for lesson in plan['lessons']),
        'planned_entries': sum(record['placement']['status'] == 'planned' for record in records),
        'meanings_present': sum(record['meaning_present'] for record in records),
        'meanings_to_author': sum(not record['meaning_present'] for record in records),
        'editorial_notes': len(notes['issues']),
        'entries_with_notes': sum(bool(record['issues']) for record in records),
        'issues_by_priority': dict(sorted(Counter(issue['priority'] for issue in notes['issues'] if issue.get('status', 'open') == 'open').items())),
        'issues_by_status': dict(sorted(Counter(issue.get('status', 'open') for issue in notes['issues']).items())),
        'example_forms': dict(sorted(Counter(record['source_example_form'] for record in records).items())),
        'teaching_modes': dict(sorted(Counter(lesson['teaching_mode'] for lesson in plan['lessons']).items())),
        'legacy_scramble_entries': sum(record['legacy_scramble_included'] for record in records),
        'mechanically_suitable_scramble_entries': sum(record['letter_scramble_mechanically_suitable'] for record in records),
        'legacy_scramble_incompatible_word_ids': [
            record['word_id'] for record in records
            if record['legacy_scramble_included'] and not record['letter_scramble_mechanically_suitable']
        ],
    }
    return {
        'schema_version': 1, 'audit_date': plan['audit_date'],
        'scope': 'Source review and draft placement; no readiness, grade-level or mastery certification.',
        'source_sha256': plan['source_sha256'], 'summary': summary, 'words': records,
    }


def table_cell(value):
    return str(value).replace('|', '\\|').replace('\n', ' ')


def render_report(catalog, active, plan, notes, audit):
    summary = audit['summary']
    words = {word['id']: word for word in catalog['words']}
    mapped = {lesson['id']: lesson for lesson in plan['lessons']}
    preserved_count = len(plan['preservation_baseline']['lessons'])
    next_group = next((group for group in plan['sets'] if group['status'] == 'planned'), None)
    next_batch = (
        f"Author Set {next_group['number']} (lessons {mapped[next_group['lesson_ids'][0]]['number']}–"
        f"{mapped[next_group['lesson_ids'][-1]]['number']}, 25 entries) next. "
        'Add meanings, direct examples, unambiguous questions and feedback; apply the relevant '
        'source-audit corrections only in that deliberate authoring change.'
    ) if next_group else 'All core lessons are active; continue with reviewed revision material.'
    lines = [
        '# Elementary: 100-lesson content map and source-word audit', '',
        f"Audit date: {plan['audit_date']}. This is an offline planning document; it does not publish lessons.", '',
        '## Decision and current boundary', '',
        'Retain the 500 legacy source entries and assign each one primary placement in 100 lessons of five entries, grouped into 20 sets. '
        f"There are now {summary['active_lessons']} active lessons. The original {preserved_count} lessons stay in their existing order; "
        'their IDs, revisions, content, word records and saved-progress keys remain unchanged.', '',
        (f"The other {summary['planned_lessons']} lessons remain reserved drafts. " if summary['planned_lessons'] else
         'All 100 core lessons have meanings, examples, five assessment questions and feedback. ')
        + 'A source entry is not automatically an age-graded vocabulary word: the collection includes abbreviations, grammar words, and the bound fragment `n\'t`. '
        'Grammar and short forms use contextual choices; supported topics include readings. Letter scrambles are available only for guided vocabulary lessons.', '',
        '| Inventory | Count |', '|---|---:|',
        f"| Source entries / primary placements | {summary['source_entries']} / {summary['source_entries']} |",
        f"| Active lessons / entries | {summary['active_lessons']} / {summary['active_entries']} |",
        f"| Planned lessons / entries | {summary['planned_lessons']} / {summary['planned_entries']} |",
        '| Target sets / lessons | 20 / 100 |',
        f"| Existing meanings / meanings still to author | {summary['meanings_present']} / {summary['meanings_to_author']} |",
        f"| Entries with editorial notes | {summary['entries_with_notes']} |",
        f"| Open / resolved editorial notes | {summary['issues_by_status'].get('open', 0)} / {summary['issues_by_status'].get('resolved', 0)} |",
        f"| Legacy standalone scramble pool | {summary['legacy_scramble_entries']} |", '',
        '## What the audit found', '',
        '- Coverage is exact: every source ID 1–500 appears once in the primary map. There are no missing entries, duplicate primary placements, duplicate case-normalised labels, or changed active lessons.',
        '- The list is not a verified graded syllabus. Words such as civil, thus, nor, legal, rate and per have explicit meanings and contextual examples. Supported topics include non-graphic readings; the course still benefits from teaching review.',
        '- The tables below retain the history of source corrections and sense decisions. Open notes are separate from applied resolutions. The original preserved lessons have not been rewritten to close editorial notes.',
        '- Inflected examples are not automatically errors. Adults, books, eyes and landed can be valid models. Compound-only and missing-target examples need a separate check.',
        '- The quantity list contains one, two, four, five, six, seven, eight and ten, but no standalone three or nine. This is a gap in thematic coverage, not a missing source ID. Add any supplementary targets only through an explicit curriculum decision.',
        '- New prose uses Australian English while retaining legacy keys such as color and ok. Colour is explained as a spelling variant; OK is a contextual display label. Locale decisions are recorded in the audit notes.', '',
        'The old 472-entry scramble pool includes ID 292 (`n\'t`), even though its A–Z letter buttons cannot enter the apostrophe. '
        'This is a recorded legacy-game defect and a separate follow-up; the pool and game were not changed by this audit.', '',
        '### Example-form checks', '', '| Form in source example | Entries |', '|---|---:|',
    ]
    lines.extend(f'| {table_cell(label)} | {count} |' for label, count in summary['example_forms'].items())
    lines.extend([
        '', '### Open editorial priorities', '', '| Priority | Open notes | Meaning |', '|---|---:|---|',
        f"| must_fix | {summary['issues_by_priority'].get('must_fix', 0)} | Correct the source model or selected sense before using it in new material. |",
        f"| decision_required | {summary['issues_by_priority'].get('decision_required', 0)} | Decide context, audience, form or locale before authoring. |",
        f"| review | {summary['issues_by_priority'].get('review', 0)} | A register, sense, phrasing or clarity note; not necessarily an error. |", '',
        'These counts are editorial findings, not automated declarations of teaching suitability. Exact coverage and automated checks do not establish a grade level or certify a syllabus.', '',
        '## Full content map', '',
        (f"Numbers 1–{summary['active_lessons']} are active. " +
         (f"Numbers {summary['active_lessons'] + 1}–100 are draft placements. " if summary['planned_lessons'] else 'All 100 core lessons are authored and active. ')) +
        'Each word below retains its existing source ID. Revision numbers for planned lessons have not been allocated.', '',
    ])
    for group in plan['sets']:
        lines.extend([
            f"### Set {group['number']}: {group['title']}", '',
            f"Status: {group['status']}. Planning tier: {group['tier']}; this is not an age, grade or CEFR rating.", '',
            '| Lesson | Stable ID and title | Five source entries | Practice plan |', '|---:|---|---|---|',
        ])
        for lesson_id in group['lesson_ids']:
            lesson = mapped[lesson_id]
            labels = ', '.join(f"{words[word_id]['word']} ({word_id})" for word_id in lesson['word_ids'])
            lines.append(f"| {lesson['number']} | `{lesson['id']}` — {table_cell(lesson['title'])} | {table_cell(labels)} | {table_cell(lesson['teaching_mode'])} |")
        lines.append('')
    lines.extend(['## Source examples and editorial actions', '',
                  'Open active-lesson notes remain an editorial backlog; changing an existing lesson later requires an explicit revision/progress decision. The audit generator never edits source examples. Applied corrections are recorded separately below.', ''])
    for priority, title in [('must_fix', 'Source fixes before authoring'), ('decision_required', 'Decisions before authoring'), ('review', 'Sense, register and clarity review')]:
        lines.extend([f'### {title}', '', '| Word / source ID | Current source example | Finding | Proposed example, if any |', '|---|---|---|---|'])
        for record in audit['words']:
            for issue in record['issues']:
                if issue['priority'] == priority and issue['status'] == 'open':
                    lines.append('| ' + ' | '.join(table_cell(value) for value in (
                        f"{record['word']} ({record['word_id']})", record['source_example'],
                        issue['detail'], issue['proposed_example'] or 'Authoring decision required; no replacement applied.',
                    )) + ' |')
        lines.append('')
    lines.extend(['### Applied corrections and resolution history', '',
                  '| Word / source ID | Previous example | Applied example | Resolution |', '|---|---|---|---|'])
    for record in audit['words']:
        for issue in record['issues']:
            if issue['status'] == 'resolved':
                resolution = issue['resolution']
                lines.append('| ' + ' | '.join(table_cell(value) for value in (
                    f"{record['word']} ({record['word_id']})", resolution['previous_example'],
                    resolution['applied_example'], resolution['date'] + ': ' + resolution['detail'],
                )) + ' |')
    lines.append('')
    lines.extend([
        '## Practice and software implications', '',
        '| Planned approach | Lessons |', '|---|---:|',
    ])
    lines.extend(f'| {table_cell(mode)} | {count} |' for mode, count in summary['teaching_modes'].items())
    lines.extend([
        '', '- Keep the existing five-word card → sentence-choice → mistake-review → result flow for suitable vocabulary lessons.',
        '- Grammar and function entries need authored sentence or dialogue contexts. Many can use the current multiple-choice renderer, but phrase/sentence-building activities are proposed additions, not implemented features.',
        '- Before activating short-form or contraction lessons, support full contraction targets, explicit case/punctuation display, and a per-lesson extra-practice choice. The current lesson player always links to an A–Z scramble; that is unsuitable for I, a, titles and the raw fragment n\'t.',
        '- Technical scramble eligibility is only a mechanical check (letters, length, distinct characters), not a teaching recommendation. Do not add the 28 omitted legacy entries to the old 472-word pool as a side effect of this plan.',
        '- Supported-context lessons require audience and tone decisions first. They are not automatically approved for younger learners merely because they have a slot in the map.',
        '- As the course grows, use set selection/collapsing and word search. Set navigation is not intended to become 100 permanently expanded cards.',
        '- Tricky-word review combines missed answers from lessons and mixed reviews into one deduplicated list. Each set has a balanced 10-question mixed review, rotating two targets per lesson. Correct tricky-word practice clears current mistakes without rewriting lesson or mixed-review scores.', '',
        'Progress backup downloads recognised Elementary lesson, mixed-review, tricky-word and restart records as a local JSON file. Restore validates the file, previews both histories, requires confirmation, checks for changes since preview and touches only the collection’s known storage keys.', '',
        'The learner-journey audit added one recommended next action, exact lesson-number search, readable set summaries and clearer field/such prompts. Optional lesson practice is grouped separately, and open lesson tabs refresh or decline stale actions before writing progress. Lesson IDs, revisions, answer keys and stored progress formats are unchanged.', '',
        '## Authoring and activation sequence', '',
        '1. Confirm the draft grouping, intended audience and locale policy. Resolve the bound-form and supported-topic decisions before those lessons are scheduled.',
        '2. ' + next_batch,
        '3. Continue through the remaining sets in reviewable batches, refining draft order where needed. Previously activated lessons stay unchanged.',
        '4. Build the practice-mode controls and contextual exercises before activating the affected sets. Add revision and navigation improvements as separate functional changes.',
        '5. Validate each batch, add it explicitly to elementary_lessons.json, and refresh this map/audit as part of the same reviewed activation. Merely adding a row to the map must not publish it.', '',
        'Batch acceptance: five targets per lesson; correct intended senses; complete meanings and examples; one unambiguous assessment per target; helpful feedback; suitable optional practice; stable existing IDs/revisions; exact coverage and regression checks.', '',
        '## Files and repeatable checks', '',
        '- `dictionary/data/elementary_content_map.json`: the reserved 100-lesson plan and preservation fingerprints.',
        '- `dictionary/data/elementary_audit_notes.json`: curated editorial findings and draft example suggestions.',
        '- `docs/learning/elementary-word-audit.json`: a record for every one of the 500 entries, including its placement, example-form check, meaning status, practice recommendation and findings.',
        '- `scripts/audit_elementary.py`: validates the map and regenerates this report and the word audit. It never writes active lesson/word data or browser storage.', '',
        'Regenerate with `python -B scripts/audit_elementary.py`. Verify without writes with `python -B scripts/audit_elementary.py --check`.', '',
        'The source fingerprints below describe the current authorised active snapshot. The separate preservation baseline pins the original lessons and their word records. Later authoring changes must deliberately refresh the map without accepting drift in that baseline.', '',
        '| Active source file | SHA-256 |', '|---|---|',
    ])
    lines.extend(f'| {name} | `{value}` |' for name, value in sorted(plan['source_sha256'].items()))
    return '\n'.join(lines) + '\n'


def generate(root=ROOT, check=False):
    catalog, active, plan, notes = load_inputs(root)
    for name in SOURCE_FILES:
        current = hashlib.sha256((root / DATA / name).read_bytes()).hexdigest()
        if current != plan['source_sha256'][name]:
            raise ValueError(f'{name} changed since the audit snapshot; review and refresh the plan explicitly.')
    audit = build_audit(catalog, active, plan, notes)
    outputs = {
        AUDIT: json.dumps(audit, ensure_ascii=False, indent=2) + '\n',
        REPORT: render_report(catalog, active, plan, notes, audit),
    }
    for relative, content in outputs.items():
        target = root / relative
        if check:
            if not target.exists() or target.read_text(encoding='utf-8') != content:
                raise ValueError(f'{relative} is missing or stale; regenerate the audit.')
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding='utf-8')
    return audit['summary']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='validate existing outputs without changing files')
    args = parser.parse_args()
    try:
        result = generate(check=args.check)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f'Audit failed: {error}\n')
    print(json.dumps(result, indent=2))
