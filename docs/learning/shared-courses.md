# Shared Learn courses and Junior audit

Updated: 2026-12-13. Junior is fully published: 120 lessons, 600 words and 24 sets. Its original five lessons and Elementary's 100 lessons remain intact. Stage 2 is fully published: 140 lessons, 700 words and 28 sets.

## Current structure

```mermaid
flowchart TD
    Home[Home and menu: Learn] --> Hub[Choose a course]
    Hub --> Elementary[Elementary: 100 published lessons]
    Hub --> Junior[Junior: 120 published lessons]
    Hub --> Stage2[Stage 2: 140 published lessons]
    Hub --> PrimaryWriting[Primary Writing: 100 published lessons]
    Hub --> AdvancedWriting[Advanced Writing: 120 published lessons]
    Hub --> Adjectives[Adjectives: 230 published lessons]
    Elementary --> Shared[Shared lesson, mixed review and tricky-word engines]
    Junior --> Shared
    Stage2 --> Shared
    PrimaryWriting --> Shared
    AdvancedWriting --> Shared
    Adjectives --> Shared
    Shared --> Progress[Progress and backups scoped to the selected course]
    Junior --> JuniorList[Existing Junior word collection]
    Stage2 --> StageList[Existing Stage 2 word collection]
```

| Address | Current behaviour |
|---|---|
| `/learn/` | Course chooser; shows the different publication states. |
| `/learn/elementary/` | Existing course and saved places, with all 100 lessons. |
| `/learn/junior/` | Full Junior course: 120 lessons, 600 words, 24 searchable sets. |
| `/learn/stage-2/` | Full Stage 2 course: 700 words, 140 lessons and 28 searchable sets. |
| `/learn/primary-writing/` | 500 source entries in 100 five-word exercises and 20 sets, split into descriptive and persuasive writing. |
| `/learn/advanced-writing/` | 600 source entries in 120 five-word exercises and 24 sets, split into descriptive and persuasive writing. |
| `/learn/adjectives/` | All 1,150 descriptive entries from the historical 1000 Adjectives collection: 230 exercises and 46 sets. See [coverage and audit](adjective-course.md). |
| `/learn/<course>/lessons/<lesson>/` | Shared player, available only when that course has published lessons. |
| `/learn/<course>/sets/<set>/review/` | Shared mixed review for the selected course and set. |
| `/learn/<course>/review/` | Selected course's tricky-word list. |
| `/learn/<course>/progress/` | Selected course's backup and restore page. |

All Junior and Stage 2 lesson, mixed-review, tricky-word and backup routes are available. Each mixed review includes only its own five lessons. Unknown lesson and set IDs return 404. Unknown courses also return 404; the loader never falls back to Elementary.

## Implementation boundaries

`dictionary/courses.py` holds the registry and common lesson hydration. New collections select fixed catalogue and lesson filenames from the registry, not from user-supplied paths. It checks source identity, word/question references, authored meanings and examples, five-lesson review sets and primary word placement.

`dictionary/learning.py` supplies shared views and course-scoped links. The original Elementary view names, routes, cache entry points and word-catalogue adapter remain for compatibility. Elementary's presentation corrections are passed only to Elementary hydration; they cannot change another course's prompts.

The existing templates and JavaScript players are reused. Course labels, return links, reference links and backup copy are now supplied by the selected course. Existing five-word lessons and five-lesson sets remain the supported shape; this step does not introduce arbitrary session sizes.

The home hero, home quick-launch card and desktop/mobile Learn links now open the chooser. Direct Elementary links elsewhere continue to work. Word Library remains the reference destination.

## Saved-progress compatibility

No migration, reset, relabelling of stored records or database change is needed. The existing storage format already separates records by collection ID. These Elementary keys remain exactly as before:

| Record | Example key |
|---|---|
| Lesson | `wordier.learn.v1.elementary.everyday-actions` |
| Mixed review | `wordier.set-review.v1.elementary.everyday-foundations` |
| Tricky-word history | `wordier.review.v1.elementary` |
| Lesson restart marker | `wordier.review.epoch.v1.elementary.everyday-actions` |

A Junior course uses `junior` in that collection component, even if a lesson ID or word ID matches Elementary. Old Elementary backups remain compatible and keep the `wordier-elementary-progress-<date>.json` filename. Another course's download uses its own collection ID in the filename.

Backup capture and restore reject empty or mixed-course lesson arrays, reject foreign collection files and foreign storage keys, and operate only on the selected course's allowlist. Restoring Junior must never reset Elementary, including records absent from the Junior backup.

## Junior data and audit

The extracted catalogue is `dictionary/data/junior_words.json`. It preserves source IDs 1-600, labels and example text from `sh_word_dict` and `sh_dict` in the legacy view module. The extraction reads literals with AST; it does not execute views or load their AI clients or credentials. The original source dictionaries and legacy pages remain unchanged.

All 600 words have authored meanings, matching examples and assessment questions. `dictionary/data/junior_lessons.json` contains 120 active lessons and 24 sets. Junior's registry status is `available`. `dictionary/data/junior_content_map.json` assigns every source entry exactly once, with active status and a definition hash for every lesson. The original first-set preservation hashes remain unchanged.

The audit is in [Junior word audit](junior-word-audit.md), with one machine-readable record for every entry in [the JSON audit](junior-word-audit.json). It distinguishes structural checks, editorial triage and proposed corrections. It is not a validated reading-level assessment or a full human proofreading pass.

The true/TRUE extraction correction is retained. Set 1 still models teach as a verb and detail as a literal small part. Later lessons model await without an extra for and justice as a noun. All 600 authoring decisions are recorded in `dictionary/data/junior_audit_notes.json`, with original examples preserved in provenance. Eight Australian display spellings retain their source labels and IDs; those lessons use meaning practice rather than a legacy-spelling letter game. Auto is explained as a usage variant, and program teaches the computing sense.

## Junior completion and maintenance

The [full Junior map](junior-content-map.md) now matches the published course. New questions use separate assessment sentences and meaning choices. Closely overlapping words are excluded as opposing answers; linking words use sentence-level interpretations. Thirteen context lessons have short readings, including health, civic and historical topics. Inflected forms explicitly connect to their base verbs.

Keep stable word IDs and published revisions when maintaining content. Do not reuse Elementary completion marks for overlapping labels. Audit any change to a published question's identity or choices for its effect on saved scores and review sessions. Run both Junior audits and course/player checks after changes. The source-preservation baseline protects the original Junior set and all four Elementary source files.

## Stage 2 completion

The [Stage 2 word audit](stage2-word-audit.md) and [content map](stage2-content-map.md) now report a complete course: 140 active lessons, 28 active sets and all 700 source IDs taught exactly once. The final expansion adds Sets 15–28, lessons 71–140: 350 authored meanings and study examples, 350 new assessment contexts with three labelled meaning choices and feedback, 70 short readings and 14 mixed reviews. Every new reading uses all five lesson targets. The complete course retains its reserved teaching modes: 52 sentence-pattern lessons, 12 guided-vocabulary lessons and 76 supported-context lessons.

The last half moves through mathematics, measurement, technology, transport, food, health, culture, history, public life and economics before applying vocabulary across contexts. Lesson 70 now links to lesson 71. Lesson 140 ends the course. The chooser and overview automatically show the full course and remove the partial-publication notice. Optional letter practice remains limited to lessons 2, 3, 10, 13, 14, 18, 38, 78, 81, 86, 87 and 89. Phrase targets and changed display spellings use meaning practice.

All 69 numbered audit proposals affecting 67 entries are applied in Learn; the final expansion resolves the remaining 34. All 26 display decisions are applied, including prime number, composite number, solar system, main course, human rights, prime minister, conventional holiday capitals and Australian spellings such as kilometre, flavour, fibre, palaeontology, naturalisation and counsellor. The raw source labels and IDs are retained. The original source, offline source catalogue and proposal file remain unchanged; the teaching catalogue and applied authoring ledger record the learner-facing corrections separately.

Mathematics examples distinguish equal-group multiplication, grouping and sharing division, part-to-whole proportion, individual coordinate values, area, perimeter and volume. Positive whole-number exponents are explained using equal base factors. Prime and composite examples explicitly exclude 1 from both groups. Related words such as progress and advancement, genuine and authentic, and anticipate and expect are allowed to overlap rather than being assigned artificial opposites.

Health readings use fictional exhibitions and stories to teach terms. They distinguish vaccine from vaccination, describe protection without guaranteeing complete immunity, and separate an allergic reaction from a simple dislike. The authoring checks used the [Australian Government immunisation explanation](https://www.health.gov.au/topics/immunisation/about-immunisation/how-immunisation-works?language=hak), [WHO vaccine explanation](https://www.who.int/news-room/feature-stories/detail/how-do-vaccines-work) and [ASCIA allergy explanation](https://www.allergy.org.au/images/pc/ASCIA_PC_What_is_Allergy_FAQ_2024.pdf). Readings explain meanings without personal treatment advice or practice instructions.

Civic and legal stories distinguish an allegation from a finding of guilt, a verdict from a sentence, bail from parole, and seeking asylum from receiving a decision. They avoid universal claims about visa rules, election methods or government titles. Targeted checks used [Legal Aid NSW on bail](https://www.legalaid.nsw.gov.au/my-problem-is-about/a-criminal-charge/bail), [Legal Aid NSW on parole](https://www.legalaid.nsw.gov.au/my-problem-is-about/my-right-as-a/prisoner/parole) and [UNHCR on asylum and refugee status](https://help.unhcr.org/global/asylum-and-refugee-status/). The patent explanation was checked against [IP Australia](https://www.ipaustralia.gov.au/patents/what-are-patents). Economic examples distinguish revenue from profit and broad inflation or recession from an isolated change; the recession explanation was checked against the [RBA education material](https://www.rba.gov.au/education/resources/explainers/recession.html). These are vocabulary examples, not personal legal or financial recommendations.

Usage decisions teach native as a place-of-origin adjective, mankind as a historical label with humankind or humanity preferred in ordinary new prose, journeyman as a traditional trade term, and juvenile through a young animal. Society can include multiple cultures. Bilingual does not impose a universal fluency threshold. The final workshop distinguishes fit as suitable size or shape from condition as an object's current state, and models overflow as a verb.

The previous 70 lesson definitions, 14 sets, 350 complete teaching records and 350 authoring ledger records are unchanged. The original map reservations and all earlier preservation baselines remain intact. Each new set adds its own lesson and word hashes. All 26 independently snapshotted Elementary/Junior data, shared script/style and Stage 2 source/audit files match their pre-expansion hashes. The map also checks all 29 protected paths. No runtime, storage key, lesson revision, backup format, database or unrelated site page changed.

Verification covers every lesson route, next-lesson links, all 28 mixed-review memberships, readable labels, complete readings, fresh question contexts and selected audit decisions. State checks exercise all 140 lesson results, every mixed review, a complete-course backup, and a pre-expansion 70-lesson backup containing scores from all earlier sets, an unfinished test tube question, a Set 14 mixed review and tricky-word history. Restoring Stage 2 retains existing Elementary and Junior records. The earlier incremental backup checks remain in place.

Both generated audits reproduce with `python Scripts/audit_stage2.py --check` and `python Scripts/audit_stage2_map.py --check`. Automated validation passes 111 Django tests, 70 audit tests and all 16 JavaScript test files, including 20 real Stage 2 state scenarios. The live preview confirms 140 lesson cards, 28 mixed reviews, the lesson 70-to-71 link, the end at lesson 140 and the correct membership of all 14 added mixed reviews. Learner trials remain outside this release at the owner's request. All planned Stage 2 content is published; future work can be maintenance driven by actual learner feedback rather than further set releases.

## Published-course verification

- The canonical course payload and the embedded Elementary payloads for course, lesson, tricky review, mixed review and backup pages match their pre-change snapshots.
- All four Elementary JSON source files remain byte-for-byte unchanged. Lesson, mixed-review, tricky-word and restart storage-key constructors remain unchanged.
- Shared-view tests use an isolated, temporary published Junior fixture to exercise all player/review/backup routes without inventing or publishing Junior content.
- Course-isolation tests deliberately reuse word, lesson and set IDs across two courses. They cover independent scores and saved places, review history, exports, foreign-backup rejection, scoped restore and changes in another course during a restore preview.
- Existing lesson, review, backup and cache checks and the reproducible source audits remain part of validation.
- Completion checks exercise all 120 real lessons and all 24 mixed reviews, including export/restore and old first-set backup compatibility. The map is reproducible with `python Scripts/audit_junior_map.py --check`, alongside the source audit.
- The completed course passes 74 Django tests, 43 source-audit tests and all 15 JavaScript test files. Checksums confirm all four Elementary source files, all 14 shared JavaScript files, the original Junior set and its 25 full word records are unchanged.
- Completion browser checks confirmed all 24 set choices, the last five lessons, Australian-spelling search, a context reading and a saved question position in lesson 120 after reload. The original Junior scores and unfinished Set 1 review remained visible after expansion. These checks used a separate local preview origin.
- Browser checks on a separate local preview completed a Junior lesson at 4/5, reloaded that result, cleared its missed word through tricky review without changing the first-try score, completed the meaning-choice lesson at 5/5, resumed a mixed review and inspected the Junior-only backup summary. The phone layout had no horizontal overflow. Elementary still showed its same saved place and result afterwards.
