// Run with: node tests/learn/test_lesson_state.js
const assert = require('assert').strict;
const fs = require('fs');
const path = require('path');
const engine = require('../../static/learn/lesson_state');
const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data', 'elementary_words.json'), 'utf8'));
const course = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data', 'elementary_lessons.json'), 'utf8'));
const lesson = Object.assign({}, course.lessons[0], {
    collection_id: course.id,
    words: course.lessons[0].word_ids.map(id => catalog.words.find(word => word.id === id)),
});
let tests = 0;
function test(name, run) { run(); tests++; console.log('PASS: ' + name); }
function next(state) { return engine.transition(lesson, state, {type: 'NEXT'}); }
function practice() {
    let state = engine.createState(lesson);
    lesson.words.forEach(() => { state = next(state); });
    return state;
}
function finishQuestions(wrongIndexes = []) {
    let state = practice();
    lesson.questions.forEach((question, index) => {
        const value = wrongIndexes.indexOf(index) === -1 ? question.word_id :
            question.option_ids.find(id => id !== question.word_id);
        state = engine.transition(lesson, state, {type: 'ANSWER', value});
        state = next(state);
    });
    return state;
}
function memoryStorage(initial) {
    const values = Object.assign({}, initial);
    return {
        getItem: key => Object.prototype.hasOwnProperty.call(values, key) ? values[key] : null,
        setItem: (key, value) => { values[key] = value; },
    };
}

test('a lesson starts with its first word and cannot move backwards past it', () => {
    const state = engine.createState(lesson);
    assert.equal(state.stage, 'learn');
    assert.equal(state.learnIndex, 0);
    assert.deepEqual(engine.transition(lesson, state, {type: 'BACK'}), state);
});
test('all five learning cards lead to practice and preserve the original state', () => {
    const state = engine.createState(lesson);
    assert.equal(next(state).learnIndex, 1);
    assert.equal(state.learnIndex, 0);
    const ready = practice();
    assert.equal(ready.stage, 'practice');
    assert.equal(ready.questionIndex, 0);
    assert.deepEqual(ready.answers, []);
});
test('a question cannot be skipped without an answer', () => {
    const state = practice();
    assert.deepEqual(next(state), state);
});
test('only an offered option can be submitted', () => {
    const state = practice();
    assert.deepEqual(engine.transition(lesson, state, {type: 'ANSWER', value: 9999}), state);
    assert.deepEqual(engine.transition(lesson, state, {type: 'ANSWER', value: '68'}), state);
});
test('an answer is recorded once, so a second click cannot change the first-try score', () => {
    const question = lesson.questions[0];
    let state = engine.transition(lesson, practice(), {type: 'ANSWER', value: question.option_ids[0]});
    assert.equal(engine.score(lesson, state), 0);
    state = engine.transition(lesson, state, {type: 'ANSWER', value: question.word_id});
    assert.equal(engine.score(lesson, state), 0);
    assert.equal(state.answers.length, 1);
});
test('five correct answers complete the lesson without an unnecessary review', () => {
    const state = finishQuestions();
    assert.equal(state.stage, 'results');
    assert.equal(engine.score(lesson, state), 5);
    assert.deepEqual(engine.missedWordIds(lesson, state), []);
    assert.deepEqual(next(state), state);
});
test('only missed words enter review, and completion waits until every one is reviewed', () => {
    let state = finishQuestions([0, 3]);
    assert.equal(state.stage, 'review');
    assert.equal(state.reviewIndex, 0);
    assert.deepEqual(engine.missedWordIds(lesson, state), [68, 242]);
    state = next(state);
    assert.equal(state.stage, 'review');
    assert.equal(state.reviewIndex, 1);
    state = next(state);
    assert.equal(state.stage, 'results');
    assert.equal(engine.score(lesson, state), 3);
});
test('a learner can finish after missing all five words without losing the honest score', () => {
    let state = finishQuestions([0, 1, 2, 3, 4]);
    for (let i = 0; i < 5; i++) state = next(state);
    assert.equal(state.stage, 'results');
    assert.equal(engine.score(lesson, state), 0);
});
test('restart clears the attempt without mutating the completed result', () => {
    const completed = finishQuestions();
    const restarted = engine.transition(lesson, completed, {type: 'RESTART'});
    assert.deepEqual(restarted, engine.createState(lesson));
    assert.equal(completed.stage, 'results');
});
test('every learning, question, feedback, review and results position can be restored', () => {
    let state = engine.createState(lesson);
    const check = () => assert.deepEqual(engine.restoreState(lesson, JSON.parse(JSON.stringify(state))), state);
    check();
    for (let i = 0; i < lesson.words.length; i++) { state = next(state); check(); }
    lesson.questions.forEach(question => {
        state = engine.transition(lesson, state, {type: 'ANSWER', value: question.option_ids.find(id => id !== question.word_id)});
        check(); state = next(state); check();
    });
    for (let i = 0; i < lesson.words.length; i++) { state = next(state); check(); }
});
test('corrupt, mismatched or impossible progress is rejected', () => {
    const fresh = engine.createState(lesson);
    const invalid = [null, [], {},
        Object.assign({}, fresh, {version: 99}),
        Object.assign({}, fresh, {lessonId: 'another-lesson'}),
        Object.assign({}, fresh, {revision: 99}),
        Object.assign({}, fresh, {learnIndex: -1}),
        Object.assign({}, fresh, {learnIndex: 5}),
        Object.assign({}, fresh, {learnIndex: 1.2}),
        Object.assign({}, fresh, {questionIndex: 5}),
        Object.assign({}, fresh, {reviewIndex: -1}),
        Object.assign({}, fresh, {stage: 'unknown'}),
        Object.assign({}, fresh, {answers: [68]}),
        Object.assign({}, practice(), {answers: [68, 77]}),
        Object.assign({}, practice(), {answers: [9999]}),
        Object.assign({}, practice(), {stage: 'review'}),
        Object.assign({}, finishQuestions(), {stage: 'review'}),
        Object.assign({}, finishQuestions([0]), {reviewIndex: 1}),
    ];
    invalid.forEach(saved => assert.equal(engine.restoreState(lesson, saved), null));
});
test('recognised saved fields are copied without accepting extra browser data', () => {
    const saved = Object.assign({}, practice(), {unexpected: '<script>bad</script>'});
    const restored = engine.restoreState(lesson, saved);
    assert.equal(restored.unexpected, undefined);
    restored.answers.push(68);
    assert.deepEqual(saved.answers, []);
});
test('saved progress survives a new page load including an answered question', () => {
    const storage = memoryStorage();
    const state = engine.transition(lesson, practice(), {type: 'ANSWER', value: 68});
    assert.equal(engine.saveProgress(lesson, state, () => storage), true);
    const loaded = engine.loadProgress(lesson, () => storage);
    assert.equal(loaded.found, true);
    assert.deepEqual(loaded.state, state);
    assert.equal(engine.score(lesson, loaded.state), 1);
});
test('a new visitor has no saved attempt', () => {
    const loaded = engine.loadProgress(lesson, () => memoryStorage());
    assert.equal(loaded.found, false);
    assert.equal(loaded.available, true);
    assert.equal(loaded.reset, false);
});
test('malformed JSON and old content revisions start safely from the beginning', () => {
    const key = engine.storageKey(lesson);
    ['not json', JSON.stringify(Object.assign({}, practice(), {revision: 0}))].forEach(raw => {
        const loaded = engine.loadProgress(lesson, () => memoryStorage({[key]: raw}));
        assert.equal(loaded.reset, true);
        assert.equal(loaded.available, true);
        assert.deepEqual(loaded.state, engine.createState(lesson));
    });
});
test('blocked storage and quota failures do not prevent taking a lesson', () => {
    const denied = () => { throw new Error('Storage unavailable'); };
    assert.equal(engine.loadProgress(lesson, denied).available, false);
    assert.equal(engine.saveProgress(lesson, practice(), denied), false);
    assert.equal(engine.saveProgress(lesson, practice(), () => ({setItem() { throw new Error('Quota full'); }})), false);
});
test('progress is isolated by collection and lesson', () => {
    const otherCollection = Object.assign({}, lesson, {collection_id: 'junior'});
    const otherLesson = Object.assign({}, lesson, {id: 'next-lesson'});
    assert.notEqual(engine.storageKey(lesson), engine.storageKey(otherCollection));
    assert.notEqual(engine.storageKey(lesson), engine.storageKey(otherLesson));
});

const allLessons = course.lessons.map((definition, index) => Object.assign({}, definition, {
    collection_id: course.id,
    number: index + 1,
    url: '/learn/elementary/lessons/' + definition.id + '/',
    words: definition.word_ids.map(id => catalog.words.find(word => word.id === id)),
}));
function completeLesson(target, missedIndex = -1) {
    let state = engine.createState(target);
    target.words.forEach(() => { state = engine.transition(target, state, {type: 'NEXT'}); });
    target.questions.forEach((question, index) => {
        const value = index === missedIndex ? question.option_ids.find(id => id !== question.word_id) : question.word_id;
        state = engine.transition(target, state, {type: 'ANSWER', value});
        state = engine.transition(target, state, {type: 'NEXT'});
    });
    while (state.stage === 'review') state = engine.transition(target, state, {type: 'NEXT'});
    return state;
}

test('all one hundred lessons can finish, restore their results and keep separate scores', () => {
    const storage = memoryStorage();
    allLessons.forEach((target, index) => {
        const state = completeLesson(target, index % 2 === 0 ? 0 : -1);
        assert.equal(state.stage, 'results');
        assert.equal(engine.score(target, state), index % 2 === 0 ? 4 : 5);
        assert.equal(engine.saveProgress(target, state, () => storage), true);
    });
    allLessons.forEach((target, index) => {
        const loaded = engine.loadProgress(target, () => storage);
        assert.equal(loaded.found, true);
        assert.equal(engine.score(target, loaded.state), index % 2 === 0 ? 4 : 5);
    });
});
test('a new course recommends the first lesson and shows no completed lessons', () => {
    const summary = engine.getCourseProgress(allLessons, () => memoryStorage());
    assert.equal(summary.completed, 0);
    assert.equal(summary.total, 100);
    assert.equal(summary.nextLesson.id, allLessons[0].id);
    assert.equal(summary.continuing, false);
    assert.equal(summary.available, true);
});
test('existing first-lesson progress survives course expansion', () => {
    const storage = memoryStorage();
    const original = engine.transition(lesson, practice(), {type: 'ANSWER', value: 68});
    engine.saveProgress(lesson, original, () => storage);
    const summary = engine.getCourseProgress(allLessons, () => storage);
    assert.equal(summary.continuing, true);
    assert.equal(summary.nextLesson.id, 'everyday-actions');
    assert.deepEqual(summary.entries[0].progress.state, original);
    assert.equal(summary.entries.filter(entry => entry.progress.found).length, 1);
});
test('finishing one lesson recommends the next unfinished lesson', () => {
    const storage = memoryStorage();
    engine.saveProgress(allLessons[0], completeLesson(allLessons[0]), () => storage);
    const summary = engine.getCourseProgress(allLessons, () => storage);
    assert.equal(summary.completed, 1);
    assert.equal(summary.nextLesson.id, allLessons[1].id);
    assert.equal(summary.continuing, false);
});
test('continue prioritises an in-progress lesson even when earlier lessons are unstarted', () => {
    const storage = memoryStorage();
    const target = allLessons[3];
    engine.saveProgress(target, engine.transition(target, engine.createState(target), {type: 'NEXT'}), () => storage);
    const summary = engine.getCourseProgress(allLessons, () => storage);
    assert.equal(summary.completed, 0);
    assert.equal(summary.nextLesson.id, target.id);
    assert.equal(summary.continuing, true);
});
test('a lesson waiting for mistake review is still in progress', () => {
    const storage = memoryStorage();
    const state = finishQuestions([1]);
    assert.equal(state.stage, 'review');
    engine.saveProgress(allLessons[0], state, () => storage);
    const summary = engine.getCourseProgress(allLessons, () => storage);
    assert.equal(summary.completed, 0);
    assert.equal(summary.continuing, true);
});
test('finishing all lessons completes the course without suggesting a nonexistent lesson', () => {
    const storage = memoryStorage();
    allLessons.forEach(target => engine.saveProgress(target, completeLesson(target), () => storage));
    const summary = engine.getCourseProgress(allLessons, () => storage);
    assert.equal(summary.completed, 100);
    assert.equal(summary.nextLesson, null);
    assert.equal(summary.continuing, false);
    const target = allLessons[2];
    engine.saveProgress(target, engine.createState(target), () => storage);
    const restarted = engine.getCourseProgress(allLessons, () => storage);
    assert.equal(restarted.completed, 99);
    assert.equal(restarted.nextLesson.id, target.id);
    assert.equal(engine.loadProgress(allLessons[0], () => storage).state.stage, 'results');
});
test('corrupt progress cannot count as a completed lesson and storage failures remain usable', () => {
    const storage = memoryStorage({[engine.storageKey(allLessons[0])]: '{bad json'});
    const summary = engine.getCourseProgress(allLessons, () => storage);
    assert.equal(summary.completed, 0);
    assert.equal(summary.nextLesson.id, allLessons[0].id);
    const blocked = engine.getCourseProgress(allLessons, () => { throw new Error('Storage blocked'); });
    assert.equal(blocked.available, false);
    assert.equal(blocked.completed, 0);
    assert.equal(blocked.nextLesson.id, allLessons[0].id);
});
console.log(tests + ' lesson state checks passed.');
