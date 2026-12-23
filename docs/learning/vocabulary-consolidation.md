# Vocabulary navigation and retirement plan

Updated: 2026-12-13. The owner has accepted the Elementary module and chosen to skip learner testing. The earlier question drafts and pilot checklist remain reference documents; they are not a release prerequisite.

## Navigation now

Home's primary Learn vocabulary button and quick-launch card now open the course chooser at `/learn/`. Desktop and mobile menus expose Learn and Word library. Elementary, the full 120-lesson Junior course and the full 140-lesson Stage 2 course are available. Existing direct links and the shared Elementary activity card still open `/learn/elementary/`.

The new Word library at `/vocabulary` (also served at `/dictionary/vocabulary`) groups the existing collections. The previous home-page vocabulary link had no matching route. Existing named-route conventions may generate the `/dictionary/` form; both addresses serve the same library.

The two destinations have different purposes:

- **Learn:** a course chooser leading to the 100-lesson Elementary course, 120-lesson Junior course and all 140 Stage 2 lessons across 28 sets. Reviews and saved progress stay separate for each course.
- **Word library:** reference collections for browsing, plus optional older practice activities.

Learn also has Primary Writing and Advanced Writing courses, with 100 and 120 five-word exercises respectively. They reuse the existing writing collections and keep separate course progress, mixed reviews and backups. The reference cards and original writing-page addresses remain available, with new links into Learn. See [the writing-course report](writing-courses.md) for source repetitions, corrections and coverage.

The course's All courses link returns to the chooser; its Browse all 500 words link still opens the Elementary catalogue. The chooser links to Word Library. Lesson content, IDs, revisions, answer keys and progress storage are unchanged. The shared-course implementation and Junior audit are documented in [Shared courses](shared-courses.md).

## First consolidation implemented

The ten-item vocabulary menu has been replaced with direct Learn and Word library links. The home-page vocabulary path now offers Elementary lessons, Review tricky words and Word library rather than repeating the individual collections.

Random primary words, random senior words and the standalone 500 Word Scramble have moved out of prominent navigation into the library's expandable More word practice section. Their existing routes and behaviour remain available. This retires their competing entry points; it does not remove the activities or their data.

Reading, writing tools, other games, bookshop and app promotions keep their existing destinations. Shared menu changes appear site-wide.

## What to retain, merge or retire next

| Existing part | Recommendation | Reason and boundary |
|---|---|---|
| Elementary Learn | Keep as the primary learning experience. | It now provides a complete guided path with progress and review. |
| 500 Elementary word catalogue | Keep as reference. | Looking up a word is different from taking a lesson. The catalogue already shares the audited Elementary source. |
| Old 20-module Elementary word carousel | Next candidate for consolidation into the catalogue. | It is a second way to browse the same 500 entries. Retain lookup, examples and useful links before removing its controls; preserve the existing word-list URL and fragment links. Not changed in this step. |
| Standalone 500 Word Scramble | Candidate for eventual retirement as a separate module. | Guided vocabulary lessons already offer optional spelling practice. The legacy game has a separate random pool and a recorded apostrophe-entry problem. It remains available in the library for now; do not describe it as fixed. |
| Random primary and senior word pages | Candidate for merging into optional practice within the library. | The two views share a random-word presentation pattern and both load junior and senior pools. Those pools are separate from the Elementary lesson source; presentation overlap does not prove their content is redundant. Keep source data until an overlap and coverage audit is done. |
| 600 Junior and 700 Stage 2 collections | Keep in the library. | Both now have complete guided Learn courses. Their word collections remain useful for reference and keep their existing addresses. |
| Primary Writing 500 and Advanced Writing 600 | Keep as writing collections. | Descriptive and persuasive writing have a different purpose from the Elementary course. Do not equate Primary Writing 500 with Elementary 500. |
| 1000 Adjectives | Keep as a reference collection with a full Learn course. | Its actual 1,150 descriptive entries now have 230 five-word exercises and 46 mixed-review sets. Reference URLs and source IDs remain intact. See [coverage and audit](adjective-course.md). |
| Alphabets and First Words | Keep in an early-learning role. | They serve learners before the Elementary reading and question flow. |

## Recommended next code change

Simplify the old Elementary word-list page into a clear reference page, using the existing searchable catalogue as its main interface and retaining a prominent Open Elementary lessons link. Remove the duplicate module carousel only after its useful word/example browsing functions and fragment behaviour are covered. Avoid expanding the Elementary course or rebuilding higher levels during that change.

After that, audit how the random-word pools and writing collections overlap. Use that evidence to choose what to merge; do not delete lists on the basis of similar page names. Any eventual route retirement should preserve useful old links with an appropriate destination, and leave existing Elementary progress interpretable.

No usage analytics were available for this review. These priorities follow the inspected routes, templates, data sources and feature overlap rather than claims about which pages users visit.

## Verification

- All 35 existing lesson and cache tests passed.
- Five entry-page addresses rendered successfully. All eight collection destinations and three optional practice pages returned HTTP 200; 22 root and `/dictionary/` legacy route aliases still resolved.
- Browser checks followed the home Learn button and the mobile menu into the course, opened the library's optional activities, and checked the desktop and narrow phone layouts. The phone checks found no horizontal overflow on the inspected home, library and course pages.
- Checksums confirmed that all 19 Elementary source, course-loader and Learn JavaScript files captured before this change remained unchanged. No browser progress was edited during the navigation checks.
