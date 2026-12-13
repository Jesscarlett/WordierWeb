# Junior vocabulary: source-word audit

Status: source-word audit; Junior has 120 published lessons. Source IDs and labels are preserved.

## Decision

All 600 source entries are retained. The thematic course has 120 five-word lessons in 24 sets. See [the full content map](junior-content-map.md) for placement and publication status.

## Readiness

| Check | Result |
|---|---|
| Source entries | 600 |
| Distinct labels | 600 |
| Examples available after matching sentence keys | 600 |
| Authored Junior meanings | 600 |
| Meanings still to author | 0 |
| Published Junior lessons | 120 |
| Recorded meaning/example authoring decisions | 600 |
| Sentence keys matched by case | 1 |
| Sentence-pattern candidates | 72 |
| Inflected source labels to connect to their base forms | 28 |
| Targets flagged for context review | 40 |
| Labels also in Elementary | 3 |
| Labels also in Stage 2 | 65 |

All 600 entries now have authored meanings, examples and assessment questions. The list includes verb forms, function words, contractions and subject vocabulary. Completion of authoring does not establish a validated reading level.

## Applied extraction fix

Junior ID 70 is `true`; its legacy sentence key is `TRUE`. The extracted catalogue matches this key case-insensitively and records the original key. This restores the example lookup in the new data without changing the label, sentence, legacy dictionaries or any Elementary data.

The legacy Junior scramble currently chooses IDs with `random.randint(1, 601)` although the source ends at 600. Record this for a focused legacy-game fix; this audit does not change that game.

## Focused example and sense decisions

| ID | Word | Source finding | Status / example or action |
|---|---|---|---|
| 52 | mine | The example uses the possessive pronoun mine. Teach in a sentence pattern, separately from a mine in the ground. | Applied: The red pencil is mine. |
| 93 | teach | The example uses teacher, a related noun, rather than the verb teach. | Applied: My sister will teach me how to fold a paper boat. |
| 117 | water | The example teaches the verb water through watered. Choose and explain that sense explicitly. | Applied: Please fill the jug with water. |
| 134 | await | The example "what the future awaits" does not clearly model await taking an object. | Applied: We await the results of the competition. |
| 236 | detail | The idiom "The devil is in the details" gives little support for a first encounter with detail. | Applied: The picture shows every detail of the tiny flower. |
| 567 | justice | The example uses just, an adjective, rather than the noun justice. | Applied: The story explores the search for justice. |

Applied examples and meanings are recorded in `dictionary/data/junior_audit_notes.json`; original example text stays in provenance. All focused sense decisions have been applied. Legacy source dictionaries are unchanged.

## Example forms

An inflection is not automatically an error. Teach the link to the source label explicitly. A related noun such as teacher does not by itself model the verb teach.

| ID | Target | Observed form | Source example |
|---|---|---|---|
| 67 | tire | tyre | The bicycle has a flat tyre. |
| 153 | favor | favour | Could you do me a favour and hold this door? |
| 159 | honor | honour | The award was an honour for the whole team. |
| 220 | center | centre | Draw a dot in the centre of the circle. |
| 447 | defense | defence | The castle walls were built for defence. |
| 513 | realize | realise | I realise that I have left my hat at home. |
| 583 | theater | theatre | We watched a play at the theatre. |
| 595 | behavior | behaviour | The class observed the birds' behaviour. |

## Spelling and sense variants

Use Australian English in new prose while retaining legacy IDs and searchable spelling aliases. Decide the sense before changing a spelling.

| ID | Source label | Applied editorial decision |
|---|---|---|
| 14 | auto | Teach auto as an informal word for car, especially in American usage; retain the source label. |
| 67 | tire | Display Australian tyre; retain source label tire and its ID. Use meaning practice rather than a US-spelling scramble. |
| 153 | favor | Display Australian favour; retain source label favor and its ID. Use meaning practice rather than a US-spelling scramble. |
| 159 | honor | Display Australian honour; retain source label honor and its ID. Use meaning practice rather than a US-spelling scramble. |
| 220 | center | Display Australian centre; retain source label center and its ID. Use meaning practice rather than a US-spelling scramble. |
| 447 | defense | Display Australian defence; retain source label defense and its ID. Use meaning practice rather than a US-spelling scramble. |
| 505 | program | Teach the computing sense; program is the Australian spelling for computer instructions. |
| 513 | realize | Display Australian realise; retain source label realize and its ID. Use meaning practice rather than a US-spelling scramble. |
| 583 | theater | Display Australian theatre; retain source label theater and its ID. Use meaning practice rather than a US-spelling scramble. |
| 595 | behavior | Display Australian behaviour; retain source label behavior and its ID. Use meaning practice rather than a US-spelling scramble. |

## Cross-course overlap

Compare senses, not just spelling. Repeated labels may teach a new sense or reinforce an earlier one. No overlapping entry has been deleted or marked complete automatically.

| Junior ID | Word | Other course / source ID | Other taught or source meaning |
|---|---|---|---|
| 70 | true | elementary / 454 | Correct and matching what really happened or exists. |
| 75 | south | elementary / 499 | A main compass direction, opposite north. |
| 76 | space | elementary / 500 | The region beyond Earth's atmosphere, where stars and planets are. |
| 88 | story | stage-2 / 459 | A narrative account of events, often with characters and a plot. |
| 109 | trial | stage-2 / 28 | A formal examination of evidence and arguments in a court of law. |
| 146 | doubt | stage-2 / 266 | To not be sure about something. |
| 161 | judge | stage-2 / 333 | A legal professional who presides over court proceedings and makes decisions. |
| 172 | rapid | stage-2 / 614 | Happening quickly or in a short amount of time. |
| 196 | affect | stage-2 / 136 | To have an effect on something. |
| 207 | artist | stage-2 / 292 | A person who creates art through various mediums, such as painting, sculpture, or music. |
| 210 | author | stage-2 / 108 | The person who writes a book or other written work. |
| 216 | budget | stage-2 / 456 | A plan that outlines expected income and expenses over a specific period. |
| 219 | career | stage-2 / 523 | The work that you do for a long period of time to earn money. |
| 222 | change | stage-2 / 395 | To become different. |
| 230 | create | stage-2 / 275 | To make something new or bring into existence. |
| 232 | decade | stage-2 / 247 | A period of 10 years. |
| 235 | design | stage-2 / 475 | The process of planning and creating objects, systems, or environments with aesthetic and functional considerations. |
| 238 | doctor | stage-2 / 566 | A trained medical professional who treats illnesses and injuries. |
| 243 | energy | stage-2 / 284 | The ability to do work or create change. |
| 246 | expect | stage-2 / 377 | To think that something will happen. |
| 249 | family | stage-2 / 357 | A group of individuals related by blood, marriage, or adoption. |
| 258 | future | stage-2 / 267 | The time that will come after the present. |
| 263 | health | stage-2 / 214 | The overall well-being of an individual, encompassing physical, mental, and social aspects. |
| 275 | market | stage-2 / 224 | The interaction between buyers and sellers where goods and services are exchanged. |
| 282 | modern | stage-2 / 296 | Pertaining to the present time or recent history. |
| 283 | moment | stage-2 / 526 | A brief and specific point in time. |
| 300 | policy | stage-2 / 350 | A set of guidelines or rules established by a government or organization. |
| 314 | result | stage-2 / 384 | The outcome or consequence of an action or process. |
| 327 | social | stage-2 / 245 | Relating to interactions and relationships between individuals and groups within a society. |
| 345 | wonder | stage-2 / 66 | A feeling of awe and amazement. |
| 354 | arrest | stage-2 / 673 | The act of detaining someone by law enforcement, often due to suspicion of a crime. |
| 369 | divide | stage-2 / 182 | To separate something into two or more parts. |
| 379 | famous | stage-2 / 22 | Well-known or talked about by many people. |
| 412 | supply | stage-2 / 678 | The amount of a product or service available for purchase. |
| 417 | volume | stage-2 / 436 | The amount of space occupied by a three-dimensional object. |
| 428 | benefit | stage-2 / 299 | Something that is good or helpful. |
| 434 | century | stage-2 / 489 | A period of 100 years. |
| 435 | certain | stage-2 / 637 | Sure or confident about something. |
| 436 | citizen | stage-2 / 144 | A member of a particular country. |
| 440 | compare | stage-2 / 293 | To find the similarities and differences between two or more things. |
| 443 | control | stage-2 / 212 | To have power over something or someone. |
| 445 | culture | stage-2 / 37 | The customs, arts, and social institutions of a particular nation or people. |
| 449 | develop | stage-2 / 480 | To grow or change over time. |
| 450 | discuss | stage-2 / 628 | To talk about something in detail. |
| 451 | disease | stage-2 / 177 | An illness that affects the body's normal functions. |
| 452 | economy | stage-2 / 597 | The system of production, distribution, and consumption of goods and services. |
| 456 | explain | stage-2 / 513 | To make something clear or understandable. |
| 458 | feeling | stage-2 / 594 | An emotional state or sensation experienced by an individual. |
| 459 | finally | stage-2 / 338 | After everything else has happened. |
| 460 | foreign | stage-2 / 92 | From another country. |
| 465 | history | stage-2 / 479 | The study of past events and human activities. |
| 469 | imagine | stage-2 / 672 | To form pictures or ideas in the mind. |
| 481 | message | stage-2 / 499 | Information or ideas conveyed through words, actions, or symbols. |
| 485 | natural | stage-2 / 255 | Existing in nature or not made by people. |
| 492 | pattern | stage-2 / 378 | A repeated sequence of elements or shapes. |
| 498 | present | stage-2 / 633 | The current moment in time. |
| 518 | science | stage-2 / 507 | The study of the natural world and how it works. |
| 524 | society | stage-2 / 49 | A group of people who share a common culture and way of life. |
| 550 | capture | stage-2 / 414 | To catch and hold something. |
| 559 | express | stage-2 / 553 | To convey thoughts, feelings, or ideas through words, actions, or art. |
| 567 | justice | stage-2 / 1 | The quality of being fair and impartial. |
| 568 | liberty | stage-2 / 599 | The state of being free from oppressive restrictions or control. |
| 583 | theater | stage-2 / 218 | A place where live performances, such as plays and musicals, are presented to an audience. |
| 586 | weather | stage-2 / 251 | The conditions of the atmosphere, such as temperature, wind, and precipitation. |
| 593 | attorney | stage-2 / 234 | A legal professional who represents clients in court and provides legal advice. |
| 594 | audience | stage-2 / 451 | A group of people who are watching or listening to something. |
| 598 | campaign | stage-2 / 627 | A series of planned actions and efforts to achieve a specific goal, often in the context of elections or social issues. |
| 599 | computer | stage-2 / 382 | A machine that can be programmed to do many different tasks, such as calculating numbers, storing information, and playing games. |

## Teaching decisions

- Teach forms such as are, did, has, was and would through sentence patterns. Teach don't in context; a letter-only scramble cannot enter its apostrophe.
- Link forms such as feet, led, ran, bought and driven to their base words without dropping their source IDs.
- Read the flagged health, safety and civic examples in context. A flag is an editorial prompt, not a declaration that a word must be removed.
- Every entry has a chosen sense, matching example and question. Overlapping synonyms are excluded as competing answers; sentence-level alternatives distinguish linking words and forms.
- Audit the proposed order for difficulty; the legacy labels Junior and Stage 2 do not establish a validated reading level.

## Method and reproducibility

The audit reads the two literal Junior dictionaries using Python AST without importing views, credentials or AI clients. It checks all 600 IDs, source labels and examples; detects exact-target forms; records known inflections, grammar candidates, locale choices and cross-course label overlap. Focused editorial notes cover the examples listed above. This is not a full human proofreading pass or learner evaluation.

The companion JSON contains one record for every source ID, including original sentence key and example, meaning status, proposed teaching mode, context flags, overlap evidence and editorial changes. These rules are editorial triage; the content map records actual lesson placement and mode.

`python Scripts/audit_junior.py --check` verifies extraction provenance and that the committed reports match the current catalogue and comparison sources. `--extract` creates the catalogue only when absent; it never overwrites authored data. Normal report generation writes only the two audit artifacts.

Elementary lesson definitions, source words, saved-progress keys and revisions are outside this audit's write scope.
