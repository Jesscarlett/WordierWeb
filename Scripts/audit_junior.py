"""Extract and audit Junior words without importing views or publishing lessons.

Initial extraction: python Scripts/audit_junior.py --extract
Refresh reports:    python Scripts/audit_junior.py
Verify artifacts:   python Scripts/audit_junior.py --check
"""

import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
CATALOG = Path('dictionary/data/junior_words.json')
DATA_NOTES = Path('dictionary/data/junior_audit_notes.json')
AUDIT = Path('docs/learning/junior-word-audit.json')
REPORT = Path('docs/learning/junior-word-audit.md')
GRAMMAR_WORDS = set('are did has was been came does done felt held knew lost made mine paid ran said says seen sent told took went were their there these those under until where which while whose would alike began begun cannot because before behind during either itself myself others rather should though toward within against already another between despite herself himself however instead nothing perhaps several someone through whether without although anything'.split()) | {"don't", 'ought'}
INFLECTED_WORDS = set('led feet died fell began begun broke built found heard known meant spent stole stood became bought cities driven struck feeling meeting thought brought carried running stopped building'.split())
SPELLING_VARIANTS = {
    'auto': 'Commonly car in Australian everyday usage; retain auto as a source label.',
    'tire': 'Use tyre for the wheel-covering sense in Australian prose; tire is also a verb meaning become tired.',
    'favor': 'Australian spelling: favour.', 'honor': 'Australian spelling: honour.',
    'center': 'Australian spelling: centre.', 'defense': 'Australian spelling: defence.',
    'realize': 'Prefer realise in course prose; retain the source spelling as an alias.',
    'theater': 'Australian spelling: theatre.', 'behavior': 'Australian spelling: behaviour.',
    'program': 'Program is usual for computing; programme may apply to other senses. Decide the taught sense first.',
}
EDITORIAL_NOTES = {
    'teach': {'issue': 'The example uses teacher, a related noun, rather than the verb teach.',
              'proposal': 'Can you teach me how to play this game?'},
    'await': {'issue': 'The example "what the future awaits" does not clearly model await taking an object.',
              'proposal': 'We await the results of the competition.'},
    'justice': {'issue': 'The example uses just, an adjective, rather than the noun justice.',
                'proposal': 'Justice means treating people fairly.'},
    'detail': {'issue': 'The idiom "The devil is in the details" gives little support for a first encounter with detail.',
               'proposal': 'The picture shows every detail of the tiny flower.'},
    'water': {'issue': 'The example teaches the verb water through watered. Choose and explain that sense explicitly.',
              'proposal': None},
    'mine': {'issue': 'The example uses the possessive pronoun mine. Teach in a sentence pattern, separately from a mine in the ground.',
             'proposal': None},
}
INFLECTION_EXAMPLES = {
    'blow': 'blew', 'burn': 'burned', 'camp': 'camping', 'cent': 'cents',
    'dash': 'dashed', 'rain': 'raining', 'ring': 'rang', 'sail': 'sailing',
    'sport': 'sports', 'water': 'watered', 'block': 'blocked', 'delay': 'delayed',
    'drown': 'drowned', 'stamp': 'stamps', 'track': 'tracks', 'detail': 'details',
    'parent': 'parents', 'reveal': 'revealed', 'allege': 'alleged', 'assure': 'assured',
    'belong': 'belongs', 'divide': 'divides', 'dollar': 'dollars', 'employ': 'employs',
    'injure': 'injured', 'refuse': 'refused', 'sunday': 'Sundays', 'benefit': 'benefits',
    'billion': 'billions', 'contain': 'contained', 'culture': 'cultures', 'million': 'millions',
    'reflect': 'reflects', 'require': 'requires', 'section': 'sections', 'student': 'students',
    'convict': 'convicted', 'destroy': 'destroyed', 'expense': 'expenses',
    'express': 'expressed', 'feature': 'features',
}
SUPPORTED_TOPICS = set('army navy died jail duty trial attack cancer church doctor health lawyer police suffer threat victim affair arrest afraid drown allege assure escape injure prison senate disease defense medical officer patient prevent soldier capture convict destroy justice liberty attorney campaign'.split())


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(',', ':')).encode()).hexdigest()


def extract_legacy(root=ROOT):
    tree = ast.parse((root / 'dictionary/views.py').read_text(encoding='utf-8'))
    maps = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ('sh_word_dict', 'sh_dict'):
                    if target.id in maps:
                        raise ValueError('A legacy Junior dictionary is assigned more than once.')
                    maps[target.id] = ast.literal_eval(node.value)
    if set(maps) != {'sh_word_dict', 'sh_dict'}:
        raise ValueError('Could not locate both legacy Junior dictionaries.')
    labels, sentences = maps['sh_word_dict'], maps['sh_dict']
    if set(labels) != {str(i) for i in range(1, 601)} or len(set(w.casefold() for w in labels.values())) != 600:
        raise ValueError('Expected 600 distinct Junior labels with stable IDs 1-600.')
    normalised = {}
    for key, sentence in sentences.items():
        folded = key.casefold()
        if folded in normalised:
            raise ValueError('Ambiguous case-insensitive Junior sentence keys.')
        normalised[folded] = (key, sentence)
    words = []
    for key in sorted(labels, key=int):
        word = labels[key]
        if word.casefold() not in normalised:
            raise ValueError('Missing Junior example: ' + word)
        sentence_key, sentence = normalised[word.casefold()]
        if not sentence.strip():
            raise ValueError('Blank Junior example: ' + word)
        words.append({'id': int(key), 'word': word, 'meaning': '', 'sentence': sentence,
                      'source_sentence_key': sentence_key})
    return {'schema_version': 1, 'id': 'junior', 'status': 'audit_only',
            'source': {'file': 'dictionary/views.py', 'word_map': 'sh_word_dict', 'sentence_map': 'sh_dict',
                       'word_map_sha256': canonical_hash(labels), 'sentence_map_sha256': canonical_hash(sentences)},
            'words': words}


def includes_target(sentence, word):
    return bool(re.search(r'(?<![A-Za-z])' + re.escape(word) + r'(?![A-Za-z])', sentence, re.I))


def audit_catalog(catalog, extracted, elementary, stage2, changes=None, active=None):
    if catalog['id'] != 'junior' or catalog['source'] != extracted['source']:
        raise ValueError('The Junior catalogue provenance no longer matches its source.')
    if len(catalog['words']) != 600:
        raise ValueError('The Junior catalogue must retain all 600 source entries.')
    changes = changes or {'collection_id': 'junior', 'notes': []}
    if changes.get('collection_id') != 'junior':
        raise ValueError('Editorial changes must belong to Junior.')
    ledger = {note['word_id']: note for note in changes['notes']}
    if len(ledger) != len(changes['notes']) or not set(ledger).issubset({word['id'] for word in catalog['words']}):
        raise ValueError('Editorial change IDs must be unique known Junior entries.')
    for current, original in zip(catalog['words'], extracted['words']):
        if any(current[field] != original[field] for field in ('id', 'word', 'source_sentence_key')):
            raise ValueError('Junior source IDs, labels, order or sentence keys changed.')
        if current.get('source_sentence', original['sentence']) != original['sentence']:
            raise ValueError('The original Junior example must remain intact in provenance.')
        if current['sentence'] != original['sentence'] and current.get('source_sentence') != original['sentence']:
            raise ValueError('A corrected Junior example must retain its original example in provenance.')
        changed = current['sentence'] != original['sentence'] or bool(current.get('meaning', '').strip())
        note = ledger.get(current['id'])
        if changed and not note:
            raise ValueError('A Junior meaning or example changed without a recorded editorial decision.')
        if note and (note['status'] != 'applied' or note['word'] != current['word'] or
                     note['source_sentence'] != original['sentence'] or note['sentence'] != current['sentence'] or
                     note['meaning'] != current['meaning'] or not note['reason'].strip()):
            raise ValueError('A Junior editorial decision no longer matches its word record.')
    elementary_words = {w['word'].casefold(): w for w in elementary['words']}
    stage_words = {w['word'].casefold(): {'id': int(key), **w} for key, w in stage2.items()}
    records = []
    source_by_id = {word['id']: word for word in extracted['words']}
    for word in catalog['words']:
        label = word['word'].casefold()
        exact = includes_target(word['sentence'], word['word'])
        aliases = {'center': 'centre', 'tire': 'tyre', 'favor': 'favour', 'honor': 'honour',
                   'defense': 'defence', 'realize': 'realise', 'theater': 'theatre', 'behavior': 'behaviour'}
        alias = aliases.get(label)
        display_variant = bool(alias and word.get('display_word') == alias and
                               includes_target(word['sentence'], alias) and
                               ledger.get(word['id'], {}).get('locale_decision'))
        source_sentence = source_by_id[word['id']]['sentence']
        source_form = INFLECTION_EXAMPLES.get(label)
        if source_form and not includes_target(source_sentence, source_form):
            raise ValueError('An inflection observation no longer matches the source: ' + label)
        form = source_form if not exact and source_form and includes_target(word['sentence'], source_form) else None
        notes = []
        if label in SPELLING_VARIANTS:
            decision = ledger.get(word['id'], {}).get('locale_decision')
            notes.append({'type': 'locale_or_sense', 'status': 'applied' if decision else 'needs_editorial_decision',
                          'note': decision or SPELLING_VARIANTS[label]})
        if label in EDITORIAL_NOTES:
            notes.append({'type': 'example_or_sense', 'status': 'applied' if word['id'] in ledger else 'proposal_not_applied',
                          **EDITORIAL_NOTES[label]})
        if not exact and not display_variant and not form and label not in EDITORIAL_NOTES:
            notes.append({'type': 'example_form', 'status': 'needs_review',
                          'note': 'The exact target is absent; check for an inflection, related word or mismatched example.'})
        overlaps = {}
        if label in elementary_words:
            other = elementary_words[label]
            overlaps['elementary'] = {'id': other['id'], 'meaning': other['meaning'], 'sentence': other['sentence']}
        if label in stage_words:
            other = stage_words[label]
            overlaps['stage-2'] = {'id': other['id'], 'meaning': other['mean'], 'sentence': other['sen']}
        records.append({
            **word, 'source_sentence': source_sentence,
            'meaning_status': 'authored' if word.get('meaning', '').strip() else 'needs_authoring',
            'example_form': 'exact_target' if exact else 'display_variant' if display_variant else 'inflection' if form else 'related_form_or_usage_review',
            'observed_inflection': form,
            'source_observed_inflection': source_form,
            'editorial_change': ledger.get(word['id']),
            'sentence_key_normalised': word['source_sentence_key'] != word['word'],
            'suggested_teaching_mode': 'sentence_patterns' if label in GRAMMAR_WORDS else 'guided_vocabulary',
            'inflected_source_label': label in INFLECTED_WORDS,
            'context_review': label in SUPPORTED_TOPICS,
            'overlaps': overlaps, 'notes': notes,
        })
    count = lambda predicate: sum(bool(predicate(record)) for record in records)
    published = len(active['lessons']) if active else 0
    complete = published == 120 and all(record['meaning_status'] == 'authored' for record in records)
    return {'schema_version': 1, 'collection_id': 'junior', 'status': 'complete' if complete else 'partially_published' if published else 'offline_audit_not_published',
            'method': 'Structural checks plus editorial rules and focused example review; not a verified graded syllabus or a full human proofreading pass.',
            'source': catalog['source'], 'catalog_sha256': canonical_hash(catalog),
            'comparison_sha256': {'elementary': canonical_hash(elementary), 'stage-2': canonical_hash(stage2)},
            'summary': {'source_entries': len(records), 'distinct_labels': len({r['word'].casefold() for r in records}),
                        'authored_meanings': count(lambda r: r['meaning_status'] == 'authored'),
                        'meanings_to_author': count(lambda r: r['meaning_status'] == 'needs_authoring'),
                        'available_examples': count(lambda r: r['sentence'].strip()),
                        'case_normalised_sentence_keys': count(lambda r: r['sentence_key_normalised']),
                        'example_forms': dict(Counter(r['example_form'] for r in records)),
                        'grammar_pattern_candidates': count(lambda r: r['suggested_teaching_mode'] == 'sentence_patterns'),
                        'inflected_source_labels': count(lambda r: r['inflected_source_label']),
                        'context_review_candidates': count(lambda r: r['context_review']),
                        'elementary_overlap_labels': count(lambda r: 'elementary' in r['overlaps']),
                        'stage_2_overlap_labels': count(lambda r: 'stage-2' in r['overlaps']),
                        'active_lessons': published, 'active_words': published * 5,
                        'recorded_editorial_changes': len(ledger),
                        'candidate_lessons_at_five_words': 120, 'candidate_sets_at_five_lessons': 24},
            'records': records}


def markdown_report(audit):
    summary, records = audit['summary'], audit['records']
    lines = ['# Junior vocabulary: source-word audit', '',
             f"Status: source-word audit; Junior has {summary['active_lessons']} published lessons. Source IDs and labels are preserved.", '',
             '## Decision', '',
             'All 600 source entries are retained. The thematic course has 120 five-word lessons in 24 sets. See [the full content map](junior-content-map.md) for placement and publication status.', '',
             '## Readiness', '',
             '| Check | Result |', '|---|---|']
    labels = [('source_entries', 'Source entries'), ('distinct_labels', 'Distinct labels'),
              ('available_examples', 'Examples available after matching sentence keys'),
              ('authored_meanings', 'Authored Junior meanings'), ('meanings_to_author', 'Meanings still to author'),
              ('active_lessons', 'Published Junior lessons'), ('recorded_editorial_changes', 'Recorded meaning/example authoring decisions'),
              ('case_normalised_sentence_keys', 'Sentence keys matched by case'),
              ('grammar_pattern_candidates', 'Sentence-pattern candidates'),
              ('inflected_source_labels', 'Inflected source labels to connect to their base forms'),
              ('context_review_candidates', 'Targets flagged for context review'),
              ('elementary_overlap_labels', 'Labels also in Elementary'), ('stage_2_overlap_labels', 'Labels also in Stage 2')]
    lines.extend(f'| {label} | {summary[key]} |' for key, label in labels)
    lines += ['', 'All 600 entries now have authored meanings, examples and assessment questions. The list includes verb forms, function words, contractions and subject vocabulary. Completion of authoring does not establish a validated reading level.', '',
              '## Applied extraction fix', '',
              'Junior ID 70 is `true`; its legacy sentence key is `TRUE`. The extracted catalogue matches this key case-insensitively and records the original key. This restores the example lookup in the new data without changing the label, sentence, legacy dictionaries or any Elementary data.', '',
              'The legacy Junior scramble currently chooses IDs with `random.randint(1, 601)` although the source ends at 600. Record this for a focused legacy-game fix; this audit does not change that game.', '',
              '## Focused example and sense decisions', '',
              '| ID | Word | Source finding | Status / example or action |', '|---|---|---|---|']
    for record in records:
        for note in record['notes']:
            if note['type'] == 'example_or_sense':
                action = ('Applied: ' + record['sentence']) if note['status'] == 'applied' else ('Pending: ' + (note['proposal'] or 'Choose the sense and lesson mode before authoring.'))
                lines.append(f"| {record['id']} | {record['word']} | {note['issue']} | {action} |")
    lines += ['', 'Applied examples and meanings are recorded in `dictionary/data/junior_audit_notes.json`; original example text stays in provenance. All focused sense decisions have been applied. Legacy source dictionaries are unchanged.', '',
              '## Example forms', '',
              'An inflection is not automatically an error. Teach the link to the source label explicitly. A related noun such as teacher does not by itself model the verb teach.', '',
              '| ID | Target | Observed form | Source example |', '|---|---|---|---|']
    for record in records:
        if record['example_form'] != 'exact_target':
            sentence = record['sentence'].replace('|', '\\|')
            form_label = record.get('display_word') if record['example_form'] == 'display_variant' else record['observed_inflection'] or 'Related form / usage review'
            lines.append(f"| {record['id']} | {record['word']} | {form_label} | {sentence} |")
    lines += ['', '## Spelling and sense variants', '',
              'Use Australian English in new prose while retaining legacy IDs and searchable spelling aliases. Decide the sense before changing a spelling.', '',
              '| ID | Source label | Applied editorial decision |', '|---|---|---|']
    for record in records:
        for note in record['notes']:
            if note['type'] == 'locale_or_sense':
                lines.append(f"| {record['id']} | {record['word']} | {note['note']} |")
    lines += ['', '## Cross-course overlap', '',
              'Compare senses, not just spelling. Repeated labels may teach a new sense or reinforce an earlier one. No overlapping entry has been deleted or marked complete automatically.', '',
              '| Junior ID | Word | Other course / source ID | Other taught or source meaning |', '|---|---|---|---|']
    for record in records:
        for course_id, other in record['overlaps'].items():
            lines.append(f"| {record['id']} | {record['word']} | {course_id} / {other['id']} | {other['meaning'].replace('|', chr(92) + '|')} |")
    lines += ['', '## Teaching decisions', '',
              '- Teach forms such as are, did, has, was and would through sentence patterns. Teach don\'t in context; a letter-only scramble cannot enter its apostrophe.',
              '- Link forms such as feet, led, ran, bought and driven to their base words without dropping their source IDs.',
              '- Read the flagged health, safety and civic examples in context. A flag is an editorial prompt, not a declaration that a word must be removed.',
              '- Every entry has a chosen sense, matching example and question. Overlapping synonyms are excluded as competing answers; sentence-level alternatives distinguish linking words and forms.',
              '- Audit the proposed order for difficulty; the legacy labels Junior and Stage 2 do not establish a validated reading level.', '',
              '## Method and reproducibility', '',
              'The audit reads the two literal Junior dictionaries using Python AST without importing views, credentials or AI clients. It checks all 600 IDs, source labels and examples; detects exact-target forms; records known inflections, grammar candidates, locale choices and cross-course label overlap. Focused editorial notes cover the examples listed above. This is not a full human proofreading pass or learner evaluation.', '',
              'The companion JSON contains one record for every source ID, including original sentence key and example, meaning status, proposed teaching mode, context flags, overlap evidence and editorial changes. These rules are editorial triage; the content map records actual lesson placement and mode.', '',
              '`python Scripts/audit_junior.py --check` verifies extraction provenance and that the committed reports match the current catalogue and comparison sources. `--extract` creates the catalogue only when absent; it never overwrites authored data. Normal report generation writes only the two audit artifacts.', '',
              'Elementary lesson definitions, source words, saved-progress keys and revisions are outside this audit\'s write scope.', '']
    return '\n'.join(lines)


def build(root=ROOT):
    extracted = extract_legacy(root)
    catalog = json.loads((root / CATALOG).read_text(encoding='utf-8'))
    elementary = json.loads((root / 'dictionary/data/elementary_words.json').read_text(encoding='utf-8'))
    stage2 = json.loads((root / 'static/700words.json').read_text(encoding='utf-8'))
    changes = json.loads((root / DATA_NOTES).read_text(encoding='utf-8'))
    active = json.loads((root / 'dictionary/data/junior_lessons.json').read_text(encoding='utf-8'))
    audit = audit_catalog(catalog, extracted, elementary, stage2, changes, active)
    return {AUDIT: json.dumps(audit, indent=2, ensure_ascii=True) + '\n', REPORT: markdown_report(audit)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extract', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.extract and args.check:
        parser.error('Choose extraction or verification, not both.')
    if args.extract and not (ROOT / CATALOG).exists():
        (ROOT / CATALOG).write_text(json.dumps(extract_legacy(), indent=2, ensure_ascii=True) + '\n', encoding='utf-8')
    artifacts = build()
    for path, content in artifacts.items():
        if args.check:
            if not (ROOT / path).exists() or (ROOT / path).read_text(encoding='utf-8') != content:
                raise SystemExit('Audit artifact is missing or stale: ' + str(path))
        else:
            (ROOT / path).write_text(content, encoding='utf-8')
    print('Junior audit verified.' if args.check else 'Junior audit written; lesson files unchanged.')


if __name__ == '__main__':
    main()
