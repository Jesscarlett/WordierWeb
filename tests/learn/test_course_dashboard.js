// Run with: node tests/learn/test_course_dashboard.js
const assert = require('assert').strict;
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const engine = require('../../static/learn/lesson_state');
const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data', 'elementary_words.json'), 'utf8'));
const course = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data', 'elementary_lessons.json'), 'utf8'));
const lessons = course.lessons.map((definition, index) => Object.assign({}, definition, {
    collection_id: course.id,
    number: index + 1,
    set_id: course.sets.find(group => group.lesson_ids.indexOf(definition.id) !== -1).id,
    url: '/learn/elementary/lessons/' + definition.id + '/',
    words: definition.word_ids.map(id => catalog.words.find(word => word.id === id)),
}));
const source = fs.readFileSync(path.join(__dirname, '..', '..', 'static', 'learn', 'course.js'), 'utf8');
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
function storage() {
    const values = {};
    return {getItem: key => values[key] || null, setItem: (key, value) => { values[key] = value; }};
}
function element() {
    const classes = new Set();
    return {textContent: '', hidden: false, href: '', classList: {
        add: name => classes.add(name), remove: name => classes.delete(name), contains: name => classes.has(name),
        toggle: (name, enabled) => enabled ? classes.add(name) : classes.delete(name),
    }};
}
function mount(store) {
    const ids = {};
    ['course-lessons-data', 'course-completion', 'course-progress-copy', 'course-progress-heading',
        'course-continue', 'course-storage-notice', 'course-next-copy'].forEach(id => { ids[id] = element(); });
    ids['course-lessons-data'].textContent = JSON.stringify(lessons);
    const cards = lessons.map(() => ({status: element(), link: element()}));
    const sets = course.sets.map(group => {
        const status = element();
        return {dataset: {setId: group.id}, status, querySelector: selector => {
            assert.equal(selector, '[data-set-progress]'); return status;
        }};
    });
    const events = {};
    vm.runInNewContext(source, {
        document: {
            getElementById: id => ids[id],
            querySelectorAll: selector => { assert.equal(selector, '[data-set-id]'); return sets; },
            querySelector: selector => {
                const index = lessons.findIndex(lesson => selector === '[data-lesson-card="' + lesson.id + '"]');
                assert.ok(index >= 0, 'the dashboard references an existing lesson card');
                return {querySelector: target => target === '[data-lesson-status]' ? cards[index].status : cards[index].link};
            },
        },
        window: {WordierLessons: engine, WordierCourseRecommendation: require('../../static/learn/course_recommendation'), localStorage: store, addEventListener: (event, handler) => { events[event] = handler; }},
    });
    return {ids, cards, sets, events};
}
function completed(lesson) {
    let state = engine.createState(lesson);
    lesson.words.forEach(() => { state = engine.transition(lesson, state, {type: 'NEXT'}); });
    lesson.questions.forEach(question => {
        state = engine.transition(lesson, state, {type: 'ANSWER', value: question.word_id});
        state = engine.transition(lesson, state, {type: 'NEXT'});
    });
    return state;
}

test('the dashboard renders one hundred lessons in twenty sets and a working first-lesson action', () => {
    const {ids, cards, sets} = mount(storage());
    assert.equal(cards.length, 100);
    assert.equal(ids['course-completion'].max, 100);
    assert.equal(ids['course-completion'].value, 0);
    assert.equal(ids['course-progress-copy'].textContent, '0 of 100 lessons complete.');
    assert.equal(ids['course-continue'].textContent, 'Start lesson 1');
    assert.equal(ids['course-continue'].href, lessons[0].url);
    cards.forEach(card => assert.equal(card.status.textContent, 'Not started'));
    sets.forEach(group => assert.equal(group.status.textContent, '0 of 5 lessons complete.'));
});
test('a completed result and an unfinished lesson produce the right labels and continue action', () => {
    const store = storage();
    engine.saveProgress(lessons[0], completed(lessons[0]), () => store);
    let active = engine.transition(lessons[2], engine.createState(lessons[2]), {type: 'NEXT'});
    engine.saveProgress(lessons[2], active, () => store);
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-completion'].value, 1);
    assert.equal(ids['course-continue'].textContent, 'Continue lesson 3');
    assert.equal(ids['course-continue'].href, lessons[2].url);
    assert.equal(cards[0].status.textContent, 'Completed \u00b7 5/5 first try');
    assert.equal(cards[0].link.textContent, 'View your result');
    assert.equal(cards[2].link.textContent, 'Continue lesson');
    assert.equal(cards[2].status.textContent, 'In progress \u00b7 Learning word 2');
    assert.equal(cards[1].status.textContent, 'Not started');
    assert.equal(sets[0].status.textContent, '1 of 5 lessons complete.');
    assert.equal(sets[1].status.textContent, '0 of 5 lessons complete.');
});
test('finishing the course offers a review instead of an invalid next lesson', () => {
    const store = storage();
    lessons.forEach(lesson => engine.saveProgress(lesson, completed(lesson), () => store));
    const {ids, sets} = mount(store);
    assert.equal(ids['course-completion'].value, 100);
    assert.equal(ids['course-progress-heading'].textContent, 'You\u2019ve finished every lesson.');
    assert.equal(ids['course-continue'].textContent, 'Review Set 1');
    assert.equal(ids['course-continue'].href, '/learn/elementary/sets/everyday-foundations/review/');
    sets.forEach(group => {
        assert.equal(group.status.textContent, '5 of 5 lessons complete.');
        assert.equal(group.status.classList.contains('is-complete'), true);
    });
});
test('browser return and storage events refresh progress without leaving stale completed labels', () => {
    const store = storage();
    engine.saveProgress(lessons[0], completed(lessons[0]), () => store);
    const {ids, cards, events} = mount(store);
    assert.equal(cards[0].status.classList.contains('is-complete'), true);
    engine.saveProgress(lessons[0], engine.createState(lessons[0]), () => store);
    events.pageshow();
    assert.equal(ids['course-completion'].value, 0);
    assert.equal(cards[0].status.classList.contains('is-complete'), false);
    assert.equal(ids['course-continue'].textContent, 'Continue lesson 1');
    engine.saveProgress(lessons[0], completed(lessons[0]), () => store);
    events.storage();
    assert.equal(ids['course-completion'].value, 1);
    assert.equal(ids['course-continue'].textContent, 'Start lesson 2');
});
test('blocked storage shows a useful notice while leaving every lesson available', () => {
    const {ids, cards} = mount({getItem() { throw new Error('Blocked'); }});
    assert.equal(ids['course-storage-notice'].hidden, false);
    assert.ok(ids['course-storage-notice'].textContent.indexOf('You can still take a lesson') >= 0);
    assert.equal(ids['course-continue'].href, lessons[0].url);
    cards.forEach(card => assert.equal(card.link.textContent, 'Start lesson'));
});

test('previously completed first set recommends its mixed review and keeps its original results', () => {
    const store = storage();
    lessons.slice(0, 5).forEach(lesson => engine.saveProgress(lesson, completed(lesson), () => store));
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-completion'].value, 5);
    assert.equal(ids['course-progress-copy'].textContent, '5 of 100 lessons complete.');
    assert.equal(ids['course-continue'].textContent, 'Review Set 1');
    assert.equal(ids['course-continue'].href, '/learn/elementary/sets/everyday-foundations/review/');
    assert.equal(sets[0].status.classList.contains('is-complete'), true);
    assert.equal(sets[1].status.textContent, '0 of 5 lessons complete.');
    cards.slice(0, 5).forEach(card => assert.equal(card.link.textContent, 'View your result'));
});

test('continue and set progress track a lesson in the second set independently', () => {
    const store = storage();
    const activeLesson = lessons[7];
    engine.saveProgress(activeLesson, engine.transition(activeLesson, engine.createState(activeLesson), {type: 'NEXT'}), () => store);
    const {ids, sets, events} = mount(store);
    assert.equal(ids['course-continue'].textContent, 'Continue lesson 8');
    assert.equal(ids['course-continue'].href, activeLesson.url);
    engine.saveProgress(activeLesson, completed(activeLesson), () => store);
    events.storage();
    assert.equal(sets[0].status.textContent, '0 of 5 lessons complete.');
    assert.equal(sets[1].status.textContent, '1 of 5 lessons complete.');
    engine.saveProgress(activeLesson, engine.createState(activeLesson), () => store);
    events.pageshow();
    assert.equal(sets[1].status.textContent, '0 of 5 lessons complete.');
    assert.equal(sets[1].status.classList.contains('is-complete'), false);
});

test('completing the original ten lessons offers pending set practice without changing their results', () => {
    const store = storage();
    lessons.slice(0, 10).forEach(lesson => engine.saveProgress(lesson, completed(lesson), () => store));
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-progress-copy'].textContent, '10 of 100 lessons complete.');
    assert.equal(ids['course-continue'].textContent, 'Review Set 1');
    assert.equal(ids['course-continue'].href, '/learn/elementary/sets/everyday-foundations/review/');
    assert.equal(sets[0].status.textContent, '5 of 5 lessons complete.');
    assert.equal(sets[1].status.textContent, '5 of 5 lessons complete.');
    assert.equal(sets[2].status.textContent, '0 of 5 lessons complete.');
    cards.slice(0, 10).forEach(card => assert.equal(card.link.textContent, 'View your result'));
    lessons.slice(0, 10).forEach(lesson => {
        assert.equal(engine.loadProgress(lesson, () => store).state.stage, 'results');
    });
});

test('a partially answered Set 3 lesson resumes in the right set and updates only its own result', () => {
    const store = storage();
    const target = lessons[11];
    let state = engine.createState(target);
    target.words.forEach(() => { state = engine.transition(target, state, {type: 'NEXT'}); });
    state = engine.transition(target, state, {type: 'ANSWER', value: target.questions[0].word_id});
    engine.saveProgress(target, state, () => store);
    const {ids, cards, sets, events} = mount(store);
    assert.equal(ids['course-continue'].textContent, 'Continue lesson 12');
    assert.equal(cards[11].status.textContent, 'In progress \u00b7 Question 1');
    const restored = engine.loadProgress(target, () => store);
    assert.equal(restored.state.answers.length, 1);
    assert.equal(engine.score(target, restored.state), 1);
    engine.saveProgress(target, completed(target), () => store);
    events.storage();
    assert.equal(sets[0].status.textContent, '0 of 5 lessons complete.');
    assert.equal(sets[1].status.textContent, '0 of 5 lessons complete.');
    assert.equal(sets[2].status.textContent, '1 of 5 lessons complete.');
});

test('completing the existing fifteen lessons offers pending mixed review while retaining all prior results', () => {
    const store = storage();
    lessons.slice(0, 15).forEach(lesson => engine.saveProgress(lesson, completed(lesson), () => store));
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-progress-copy'].textContent, '15 of 100 lessons complete.');
    assert.equal(ids['course-continue'].textContent, 'Review Set 1');
    assert.equal(ids['course-continue'].href, '/learn/elementary/sets/everyday-foundations/review/');
    sets.slice(0, 3).forEach(group => assert.equal(group.status.textContent, '5 of 5 lessons complete.'));
    assert.equal(sets[3].status.textContent, '0 of 5 lessons complete.');
    cards.slice(0, 15).forEach(card => assert.equal(card.link.textContent, 'View your result'));
});

test('completing twenty existing lessons recommends pending mixed review and preserves their results', () => {
    const store = storage();
    lessons.slice(0, 20).forEach(lesson => engine.saveProgress(lesson, completed(lesson), () => store));
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-progress-copy'].textContent, '20 of 100 lessons complete.');
    assert.equal(ids['course-continue'].textContent, 'Review Set 1');
    assert.equal(ids['course-continue'].href, '/learn/elementary/sets/everyday-foundations/review/');
    sets.slice(0, 4).forEach(group => assert.equal(group.status.textContent, '5 of 5 lessons complete.'));
    assert.equal(sets[4].status.textContent, '0 of 5 lessons complete.');
    cards.slice(0, 20).forEach(card => assert.equal(card.link.textContent, 'View your result'));
});
test('completing twenty-five existing lessons offers pending mixed review without rewriting saved results', () => {
    const store = storage();
    lessons.slice(0, 25).forEach(lesson => engine.saveProgress(lesson, completed(lesson), () => store));
    const saved = lessons.slice(0, 25).map(lesson => store.getItem(engine.storageKey(lesson)));
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-progress-copy'].textContent, '25 of 100 lessons complete.');
    assert.equal(ids['course-continue'].textContent, 'Review Set 1');
    assert.equal(ids['course-continue'].href, '/learn/elementary/sets/everyday-foundations/review/');
    sets.slice(0, 5).forEach(group => assert.equal(group.status.textContent, '5 of 5 lessons complete.'));
    assert.equal(sets[5].status.textContent, '0 of 5 lessons complete.');
    cards.slice(0, 25).forEach(card => assert.equal(card.link.textContent, 'View your result'));
    lessons.slice(0, 25).forEach((lesson, index) => {
        assert.equal(store.getItem(engine.storageKey(lesson)), saved[index]);
        assert.equal(engine.loadProgress(lesson, () => store).state.stage, 'results');
    });
});

test('an answered Set 5 question resumes unchanged after Set 6 is added', () => {
    const store = storage();
    const target = lessons[24];
    let state = engine.createState(target);
    target.words.forEach(() => { state = engine.transition(target, state, {type: 'NEXT'}); });
    state = engine.transition(target, state, {type: 'ANSWER', value: target.questions[0].word_id});
    engine.saveProgress(target, state, () => store);
    const saved = store.getItem(engine.storageKey(target));
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-continue'].textContent, 'Continue lesson 25');
    assert.equal(cards[24].status.textContent, 'In progress \u00b7 Question 1');
    assert.equal(sets[5].status.textContent, '0 of 5 lessons complete.');
    assert.equal(store.getItem(engine.storageKey(target)), saved);
    assert.deepEqual(engine.loadProgress(target, () => store).state, state);
});
test('completing thirty existing lessons recommends pending mixed review and keeps saved results intact', () => {
    const store = storage();
    lessons.slice(0, 30).forEach(lesson => engine.saveProgress(lesson, completed(lesson), () => store));
    const saved = lessons.slice(0, 30).map(lesson => store.getItem(engine.storageKey(lesson)));
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-progress-copy'].textContent, '30 of 100 lessons complete.');
    assert.equal(ids['course-continue'].textContent, 'Review Set 1');
    assert.equal(ids['course-continue'].href, '/learn/elementary/sets/everyday-foundations/review/');
    sets.slice(0, 6).forEach(group => assert.equal(group.status.textContent, '5 of 5 lessons complete.'));
    assert.equal(sets[6].status.textContent, '0 of 5 lessons complete.');
    cards.slice(0, 30).forEach(card => assert.equal(card.link.textContent, 'View your result'));
    lessons.slice(0, 30).forEach((lesson, index) => {
        assert.equal(store.getItem(engine.storageKey(lesson)), saved[index]);
        assert.equal(engine.loadProgress(lesson, () => store).state.stage, 'results');
    });
});

test('a partially answered Set 6 lesson resumes unchanged after Set 7 is added', () => {
    const store = storage();
    const target = lessons[29];
    let state = engine.createState(target);
    target.words.forEach(() => { state = engine.transition(target, state, {type: 'NEXT'}); });
    state = engine.transition(target, state, {type: 'ANSWER', value: target.questions[0].word_id});
    engine.saveProgress(target, state, () => store);
    const saved = store.getItem(engine.storageKey(target));
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-continue'].textContent, 'Continue lesson 30');
    assert.equal(cards[29].status.textContent, 'In progress \u00b7 Question 1');
    assert.equal(sets[6].status.textContent, '0 of 5 lessons complete.');
    assert.equal(store.getItem(engine.storageKey(target)), saved);
    assert.deepEqual(engine.loadProgress(target, () => store).state, state);
});
test('completing thirty-five existing lessons offers pending mixed review without changing saved results', () => {
    const store = storage();
    lessons.slice(0, 35).forEach(lesson => engine.saveProgress(lesson, completed(lesson), () => store));
    const saved = lessons.slice(0, 35).map(lesson => store.getItem(engine.storageKey(lesson)));
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-progress-copy'].textContent, '35 of 100 lessons complete.');
    assert.equal(ids['course-continue'].textContent, 'Review Set 1');
    assert.equal(ids['course-continue'].href, '/learn/elementary/sets/everyday-foundations/review/');
    sets.slice(0, 7).forEach(group => assert.equal(group.status.textContent, '5 of 5 lessons complete.'));
    assert.equal(sets[7].status.textContent, '0 of 5 lessons complete.');
    cards.slice(0, 35).forEach(card => assert.equal(card.link.textContent, 'View your result'));
    lessons.slice(0, 35).forEach((lesson, index) => {
        assert.equal(store.getItem(engine.storageKey(lesson)), saved[index]);
        assert.equal(engine.loadProgress(lesson, () => store).state.stage, 'results');
    });
});

test('a partially answered Set 7 lesson resumes unchanged after Set 8 is added', () => {
    const store = storage();
    const target = lessons[34];
    let state = engine.createState(target);
    target.words.forEach(() => { state = engine.transition(target, state, {type: 'NEXT'}); });
    state = engine.transition(target, state, {type: 'ANSWER', value: target.questions[0].word_id});
    engine.saveProgress(target, state, () => store);
    const saved = store.getItem(engine.storageKey(target));
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-continue'].textContent, 'Continue lesson 35');
    assert.equal(cards[34].status.textContent, 'In progress \u00b7 Question 1');
    assert.equal(sets[7].status.textContent, '0 of 5 lessons complete.');
    assert.equal(store.getItem(engine.storageKey(target)), saved);
    assert.deepEqual(engine.loadProgress(target, () => store).state, state);
});
test('the completed course offers pending practice after the original forty lessons without changing their results', () => {
    const store = storage();
    lessons.slice(0, 40).forEach(lesson => engine.saveProgress(lesson, completed(lesson), () => store));
    const saved = lessons.slice(0, 40).map(lesson => store.getItem(engine.storageKey(lesson)));
    const {ids, cards, sets} = mount(store);
    assert.equal(ids['course-progress-copy'].textContent, '40 of 100 lessons complete.');
    assert.equal(ids['course-continue'].textContent, 'Review Set 1');
    assert.equal(ids['course-continue'].href, '/learn/elementary/sets/everyday-foundations/review/');
    sets.slice(0, 8).forEach(group => assert.equal(group.status.textContent, '5 of 5 lessons complete.'));
    sets.slice(8).forEach(group => assert.equal(group.status.textContent, '0 of 5 lessons complete.'));
    cards.slice(0, 40).forEach(card => assert.equal(card.link.textContent, 'View your result'));
    lessons.slice(0, 40).forEach((lesson, index) => assert.equal(store.getItem(engine.storageKey(lesson)), saved[index]));
});
console.log(count + ' dashboard checks passed.');
