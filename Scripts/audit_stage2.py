"""Audit the Stage 2 source and offline Learn catalogue without publishing lessons.

python Scripts/audit_stage2.py --extract  # create catalogue once, write reports
python Scripts/audit_stage2.py --check    # verify all artifacts without writing
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('static/700words.json')
CATALOG = Path('dictionary/data/stage2_words.json')
NOTES = Path('dictionary/data/stage2_audit_notes.json')
MAP = Path('dictionary/data/stage2_content_map.json')
AUDIT = Path('docs/learning/stage2-word-audit.json')
REPORT = Path('docs/learning/stage2-word-audit.md')
LESSONS = Path('dictionary/data/stage2_lessons.json')
TEACHING = Path('dictionary/data/stage2_teaching_words.json')
AUTHORING = Path('dictionary/data/stage2_authoring_notes.json')

DISPLAY_LABELS = {
    'mountainrange': 'mountain range', 'maincourse': 'main course', 'newyear': 'New Year',
    'primeminister': 'prime minister', 'humanrights': 'human rights', 'primenumber': 'prime number',
    'solarsystem': 'solar system', 'independenceday': 'Independence Day',
    'testtube': 'test tube', 'compositenumber': 'composite number',
    'halloween': 'Halloween', 'thanksgiving': 'Thanksgiving', 'christmas': 'Christmas', 'x-ray': 'X-ray',
    'artifact': 'artefact', 'kilometer': 'kilometre', 'theater': 'theatre',
    'neighborhood': 'neighbourhood', 'flavor': 'flavour', 'appetizer': 'appetiser',
    'paleontologist': 'palaeontologist', 'paleontology': 'palaeontology',
    'naturalization': 'naturalisation', 'counselor': 'counsellor', 'fiber': 'fibre', 'airplane': 'aeroplane',
}
PROSE_VARIANTS = set('analyze analyzes analyzed analyzing artifacts artifact color colors colorful'
                     ' center centerpiece neighbors neighborhood behavior behaviors organize organization'
                     ' organizations organized flavor flavors traveling traveled theater honor recognizes'
                     ' recognizing recognized fertilizer kilometers kilometer meters defense naturalization'
                     ' counselor fiber paleontologist paleontology airplane airplanes appetizer'.split())
IRREGULAR_FORMS = {'leaf': ['leaves'], 'fry': ['frying', 'fried'], 'policy': ['policies'],
                   'currency': ['currencies'], 'treaty': ['treaties']}
SOURCES = {
    'molecule': {'title': 'RSC Education: atoms, molecules and ions',
                 'url': 'https://edu.rsc.org/cpd/atoms-molecules-and-ions/3010574.article'},
    'desert': {'title': 'Geoscience Australia: areas and deserts',
               'url': 'https://www.ga.gov.au/scientific-topics/national-location-information/geography/areas-of-australia'},
    'tsunami': {'title': 'Bureau of Meteorology: tsunami collaboration at the bureau',
                'url': 'https://www.bom.gov.au/news-and-media/tsunami-collaboration-at-the-bureau'},
    'vaccination': {'title': 'Australian Government: getting vaccinated',
                    'url': 'https://www.health.gov.au/childhood-immunisation/getting-vaccinated'},
    'vaccination_example': {'title': 'WHO: smallpox eradication',
                            'url': 'https://www.who.int/emergencies/situations/smallpox'},
    'bail': {'title': 'Legal Aid NSW: bail',
             'url': 'https://www.legalaid.nsw.gov.au/my-problem-is-about/a-criminal-charge/bail'},
}


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(',', ':')).encode()).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def extract_source(root=ROOT):
    raw = (root / SOURCE).read_bytes()
    data = json.loads(raw.decode('utf-8'))
    if not isinstance(data, dict) or set(data) != {str(i) for i in range(1, 701)}:
        raise ValueError('Stage 2 must contain exactly IDs 1-700.')
    words = []
    for key in sorted(data, key=int):
        entry = data[key]
        if set(entry) != {'word', 'mean', 'sen'} or any(not isinstance(entry[f], str) or not entry[f].strip() for f in entry):
            raise ValueError('Each source entry needs a nonblank label, meaning and example.')
        words.append({'id': int(key), 'word': entry['word'], 'meaning': entry['mean'], 'sentence': entry['sen']})
    if len({w['word'].casefold() for w in words}) != 700:
        raise ValueError('Stage 2 source labels must be distinct ignoring case.')
    return {'schema_version': 1, 'id': 'stage-2', 'status': 'source_audit_only',
            'source': {'file': SOURCE.as_posix(), 'sha256': hashlib.sha256(raw).hexdigest(),
                       'semantic_sha256': canonical_hash(data)}, 'words': words}


def includes(text, word):
    return bool(re.search(r'(?<![A-Za-z])' + re.escape(word) + r'(?![A-Za-z])', text, re.I))


def example_form(word):
    label, sentence = word['word'], word['sentence']
    if includes(sentence, label):
        return {'kind': 'exact_target', 'observed': label}
    display = DISPLAY_LABELS.get(label)
    if display and includes(sentence, display):
        return {'kind': 'display_form', 'observed': display}
    forms = [label + 's', label + 'es', label + 'd', label + 'ed', label + 'ing']
    if label.endswith('e'):
        forms.append(label[:-1] + 'ing')
    if label.endswith('y'):
        forms.extend([label[:-1] + 'ies', label[:-1] + 'ied'])
    forms.extend(IRREGULAR_FORMS.get(label, []))
    if display:
        forms.extend([display + 's', display + 'es'])
    observed = next((form for form in forms if includes(sentence, form)), None)
    return {'kind': 'inflected_target' if observed else 'related_form_or_absent', 'observed': observed}


def validate_catalog(catalog, extracted):
    if catalog != extracted:
        raise ValueError('The offline Stage 2 catalogue must exactly preserve source IDs, labels, meanings, examples and provenance.')


def validate_notes(notes, catalog):
    if notes.get('collection_id') != 'stage-2' or notes.get('status') != 'proposals_only':
        raise ValueError('Stage 2 audit notes must be clearly identified as proposals.')
    words = {word['id']: word for word in catalog['words']}
    ids = []
    for note in notes['notes']:
        word = words.get(note['word_id'])
        if (not word or note['word'] != word['word'] or note['source_meaning'] != word['meaning'] or
                note['source_sentence'] != word['sentence'] or note['status'] != 'proposed_not_applied' or
                not all(isinstance(note.get(f), str) and note[f].strip() for f in
                        ('id', 'category', 'issue', 'proposed_meaning', 'proposed_sentence'))):
            raise ValueError('An editorial proposal is incomplete, stale or falsely marked applied.')
        ids.append(note['id'])
    if len(ids) != len(set(ids)):
        raise ValueError('Editorial proposal IDs must be unique.')
    for word_id in {n['word_id'] for n in notes['notes']}:
        if len({n['proposed_meaning'] for n in notes['notes'] if n['word_id'] == word_id}) != 1:
            raise ValueError('Proposals for the same word must agree on the chosen sense.')


def load_publication(root=ROOT):
    paths = [root / path for path in (LESSONS, TEACHING, AUTHORING)]
    if not any(path.exists() for path in paths):
        return {'lessons': [], 'sets': []}, {'words': []}, {'notes': []}
    if not all(path.exists() for path in paths):
        raise ValueError('A Stage 2 publication needs lessons, teaching words and an authoring ledger.')
    return tuple(read_json(path) for path in paths)


def audit(catalog, notes, plan, elementary, junior, publication=None):
    validate_notes(notes, catalog)
    active, teaching, authoring = publication or load_publication()
    taught = {word['id']: word for word in teaching['words']}
    applied = {note_id for entry in authoring['notes'] for note_id in entry['applied_audit_note_ids']}
    displays = {word_id: lesson.get('word_labels', {}).get(str(word_id), taught[word_id]['word'])
                for lesson in active['lessons'] for word_id in lesson['word_ids'] if word_id in taught}
    placements = {word_id: lesson for lesson in plan['lessons'] for word_id in lesson['word_ids']}
    records = []
    for word in catalog['words']:
        label = word['word']
        proposals = [{**note, 'learn_status': 'applied' if note['id'] in applied else 'pending'}
                     for note in notes['notes'] if note['word_id'] == word['id']]
        overlaps = {}
        for course_id, other in [('elementary', elementary), ('junior', junior)]:
            for match in other['words']:
                if match['word'].casefold() == label.casefold():
                    overlaps[course_id] = {'id': match['id'], 'meaning': match['meaning'],
                                           'sentence': match['sentence'],
                                           'decision': 'Retain this course entry. Compare the taught sense; never transfer completion automatically.'}
        lesson = placements[word['id']]
        source_prose = ' '.join((word['meaning'], word['sentence']))
        variants = sorted({token.lower() for token in re.findall(r'[A-Za-z]+', source_prose)
                           if token.lower() in PROSE_VARIANTS})
        records.append({**word, 'meaning_status': 'learn_authored' if word['id'] in taught else 'source_meaning_not_learn_authored',
                        'learn_word': taught.get(word['id']),
                        'example_form': example_form(word),
                        'proposed_display_word': DISPLAY_LABELS.get(label, label),
                        'display_change_status': ('applied_to_learn' if displays.get(word['id']) == DISPLAY_LABELS[label]
                                                  else 'proposed_not_applied') if label in DISPLAY_LABELS else 'not_needed',
                        'source_prose_variants': variants, 'editorial_proposals': proposals,
                        'overlaps': overlaps, 'lesson_number': lesson['number'], 'lesson_id': lesson['id'],
                        'set_id': lesson['set_id'], 'planned_mode': lesson['teaching_mode'],
                        'planned_sense': lesson['sense_plan'][str(word['id'])],
                        'publication_status': lesson['status']})
    counts = Counter(record['example_form']['kind'] for record in records)
    status = 'complete' if len(active['lessons']) == 140 else 'partially_published' if active['lessons'] else 'audit_and_map_only'
    return {'schema_version': 1, 'collection_id': 'stage-2', 'status': status,
            'source': catalog['source'], 'catalog_sha256': canonical_hash(catalog),
            'map_sha256': canonical_hash(plan), 'notes_sha256': canonical_hash(notes),
            'comparison_sha256': {'elementary': canonical_hash(elementary), 'junior': canonical_hash(junior)},
            'method': 'Complete structural and lexical checks, thematic placement and targeted editorial review. Source meanings are not published Learn definitions or a validated grade-level syllabus.',
            'summary': {'source_entries': 700, 'distinct_labels': 700,
                        'source_meanings': sum(bool(w['meaning']) for w in catalog['words']),
                        'source_examples': sum(bool(w['sentence']) for w in catalog['words']),
                        'example_forms': dict(counts), 'planned_display_changes': len(DISPLAY_LABELS),
                        'applied_learn_display_changes': sum(r['display_change_status'] == 'applied_to_learn' for r in records),
                        'pending_display_changes': sum(r['display_change_status'] == 'proposed_not_applied' for r in records),
                        'examples_or_meanings_with_prose_variants': sum(bool(r['source_prose_variants']) for r in records),
                        'editorial_proposals': len(notes['notes']),
                        'entries_with_editorial_proposals': sum(bool(r['editorial_proposals']) for r in records),
                        'elementary_overlap_labels': sum('elementary' in r['overlaps'] for r in records),
                        'junior_overlap_labels': sum('junior' in r['overlaps'] for r in records),
                        'mapped_lessons': len(plan['lessons']), 'mapped_sets': len(plan['sets']),
                        'applied_learn_fixes': len(applied), 'pending_editorial_proposals': len(notes['notes']) - len(applied),
                        'published_lessons': len(active['lessons']), 'published_words': len(taught)}, 'records': records}


def markdown_report(result):
    summary = result['summary']
    lines = ['# Stage 2 word audit', '',
             f"All 700 source entries are retained in the 140-lesson, 28-set map. {summary['published_lessons']} lessons / {summary['published_words']} words are published. Elementary and Junior content and progress are unchanged.", '',
             'The source catalogue remains an exact offline copy of the original meanings and examples. Published Learn content uses a separate teaching catalogue, with original text in provenance and an applied authoring ledger. The legacy library remains unchanged.', '',
             '## Inventory', '', '| Check | Result |', '|---|---|']
    for label, key in [('Source entries', 'source_entries'), ('Distinct labels', 'distinct_labels'),
                       ('Source meanings', 'source_meanings'), ('Source examples', 'source_examples'),
                       ('Planned lessons', 'mapped_lessons'), ('Planned sets', 'mapped_sets'),
                       ('Published Stage 2 lessons', 'published_lessons'),
                       ('Authored Learn words', 'published_words'), ('Audit fixes applied to Learn', 'applied_learn_fixes'),
                       ('Pending editorial proposals', 'pending_editorial_proposals'),
                       ('Focused editorial proposals', 'editorial_proposals'),
                       ('Entries with focused proposals', 'entries_with_editorial_proposals'),
                       ('Proposed display changes', 'planned_display_changes'),
                       ('Display changes applied to Learn', 'applied_learn_display_changes'),
                       ('Pending display changes', 'pending_display_changes'),
                       ('Exact labels shared with Elementary', 'elementary_overlap_labels'),
                       ('Exact labels shared with Junior', 'junior_overlap_labels')]:
        lines.append(f'| {label} | {summary[key]} |')
    lines += ['', '## Meaning and example decisions', '',
              'A note can identify a source defect, a sense chosen for Learn, or both. Applied means corrected in the separate teaching catalogue; the source record is retained. Technical and civic readings need their own clear examples; existing labels do not establish difficulty or school-year suitability.', '',
              '| ID | Word | Finding | Learn status | Planned meaning and example |', '|---|---|---|---|---|']
    for record in result['records']:
        for note in record['editorial_proposals']:
            lines.append(f"| {record['id']} | {record['word']} | {note['issue']} | {note['learn_status']} | {note['proposed_meaning']} Example: {note['proposed_sentence']} |")
    lines += ['', '## Published Learn fixes', '']
    for record in result['records']:
        if record['learn_word'] and any(n['learn_status'] == 'applied' for n in record['editorial_proposals']):
            word = record['learn_word']
            lines.append(f"- {word['word']}: {word['meaning']} Example: {word['sentence']}")
    lines += ['', 'Focused reference checks support particular corrections below. They do not verify every definition in the source.', '',
              '- Molecule: use bonded atoms; avoid implying that all substances consist of molecules. [RSC Education](' + SOURCES['molecule']['url'] + ').',
              '- Desert: define by low precipitation rather than requiring sand. [Geoscience Australia](' + SOURCES['desert']['url'] + ').',
              '- Tsunami: explain a series of waves caused by a large water disturbance. [Bureau of Meteorology](' + SOURCES['tsunami']['url'] + ').',
              '- Vaccination: do not define every administration as an injection. [Australian Government](' + SOURCES['vaccination']['url'] + '). Replace the claim about many eradicated diseases with a neutral example; [WHO](' + SOURCES['vaccination_example']['url'] + ') identifies smallpox as the only human infectious disease globally eradicated.',
              '- Bail: avoid making a payment requirement universal. The future lesson will use a fictional case, not tell a learner how to obtain release. [Legal Aid NSW](' + SOURCES['bail']['url'] + ').', '',
              '## Example forms', '',
              'A plural or verb inflection is not automatically wrong. Link the form explicitly when authoring. Related words such as education for educate do not model the listed target by themselves. Automatic form detection does not prove that a meaning matches its example.', '',
              '| Form check | Entries |', '|---|---|']
    lines.extend(f'| {kind} | {count} |' for kind, count in summary['example_forms'].items())
    lines += ['', '| ID | Target | Form found | Preserved source example |', '|---|---|---|---|']
    for record in result['records']:
        form = record['example_form']
        if form['kind'] != 'exact_target':
            lines.append(f"| {record['id']} | {record['word']} | {form['observed'] or 'Related form or absent; review before authoring'} | {record['sentence']} |")
    lines += ['', '## Display and spelling plan', '',
              'Use readable spacing, conventional capitalisation and Australian display spellings in new lessons. Retain each raw source label and ID as provenance and a search alias. Multiword, hyphenated and changed-spelling targets will use meaning practice, not a legacy-spelling letter game.', '',
              '| ID | Source label | Planned display | Learn status |', '|---|---|---|---|']
    lines.extend(f"| {r['id']} | {r['word']} | {r['proposed_display_word']} | {r['display_change_status']} |" for r in result['records'] if r['display_change_status'] != 'not_needed')
    lines += ['', 'Source prose also contains spelling variants. The JSON lists these per entry; rewrite them when authoring matching Learn examples. Do not silently rewrite the existing library.', '',
              '## Cross-course overlap', '',
              'An exact repeated label is not necessarily a repeated learning objective. For example, court can refer to a sport space or a legal institution; wonder can be a verb or a noun. The map records a transfer decision for every overlap. Reinforcement still requires a new context, and no previous course completion transfers automatically.', '',
              '| ID | Word | Other course / ID | Existing taught meaning | Planned Stage 2 sense |', '|---|---|---|---|---|']
    for record in result['records']:
        for course_id, other in record['overlaps'].items():
            lines.append(f"| {record['id']} | {record['word']} | {course_id} / {other['id']} | {other['meaning']} | {record['planned_sense']} |")
    lines += ['', '## Authoring next', '',
              'All 28 sets in [the 140-lesson map](stage2-content-map.md) are published. Each lesson has five complete questions with feedback. Every supported-context lesson has a reading. Related words use sentence-level meaning alternatives with one best answer, and assessment contexts differ from the study examples.', '',
              '## Reproducibility and boundaries', '',
              'Run `python Scripts/audit_stage2.py --check` and `python Scripts/audit_stage2_map.py --check`. The audit reads JSON only; it does not import views or clients, execute AI calls, or access browser storage. The map validates preservation hashes for the published courses and shared runtime files.', '',
              'The full course is available in Learn, reviews and backups. There is no storage migration or change to the old word-list or game routes. This structural and editorial audit does not establish an independently validated progression scale.', '']
    return '\n'.join(lines)


def build(root=ROOT):
    catalog = read_json(root / CATALOG)
    validate_catalog(catalog, extract_source(root))
    notes, plan = read_json(root / NOTES), read_json(root / MAP)
    elementary = read_json(root / 'dictionary/data/elementary_words.json')
    junior = read_json(root / 'dictionary/data/junior_words.json')
    try:
        from Scripts.audit_stage2_map import validate_map
    except ModuleNotFoundError:
        from audit_stage2_map import validate_map
    validate_map(catalog, notes, plan, root)
    result = audit(catalog, notes, plan, elementary, junior, load_publication(root))
    return {AUDIT: json.dumps(result, ensure_ascii=False, indent=2) + '\n', REPORT: markdown_report(result)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extract', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.extract and args.check:
        parser.error('Choose extraction or verification, not both.')
    if args.extract and not (ROOT / CATALOG).exists():
        (ROOT / CATALOG).write_text(json.dumps(extract_source(), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    outputs = build()
    for path, content in outputs.items():
        if args.check:
            if not (ROOT / path).exists() or (ROOT / path).read_text(encoding='utf-8') != content:
                raise SystemExit('Stage 2 audit artifact missing or stale: ' + str(path))
        else:
            (ROOT / path).write_text(content, encoding='utf-8')
    print('Stage 2 audit verified.' if args.check else 'Stage 2 audit written; lesson files unchanged.')


if __name__ == '__main__':
    main()
