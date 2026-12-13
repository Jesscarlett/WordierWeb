// Run with: node tests/learn/test_review_state.js
const assert = require('assert').strict;
const review = require('../../static/learn/review_state');
const {lessons, storage, saveAttempt, engine} = require('./review_test_helpers');
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
function act(store, state, action) { return review.transition(lessons, state, action, () => store); }
function itemFor(store, state) {
    const ref = state.session.items[state.session.position];
    return review.view(lessons, state, () => store).items.find(item => item.key === ref.key);
}
function finish(store, state, wrong = false) {
    while (state.session && !state.session.done) {
        const item = itemFor(store, state);
        state = act(store, state, {type: 'ANSWER', value: wrong ? item.question.option_ids.find(id => id !== item.question.word_id) : item.question.word_id});
        state = act(store, state, {type: 'NEXT'});
    }
    review.save('elementary', state, () => store);
    return state;
}

test('a new learner has an empty review list and loading it writes nothing', () => {
    const store = storage(), loaded = review.load(lessons, () => store);
    assert.equal(loaded.queue.length, 0); assert.equal(loaded.state.session, null);
    assert.equal(loaded.available, true); assert.deepEqual(store.values, {});
});
test('missed answers from different lessons and partial attempts form one unique list', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0, 2]); saveAttempt(store, lessons[95], [4]);
    let partial = engine.createState(lessons[1]);
    lessons[1].words.forEach(() => { partial = engine.transition(lessons[1], partial, {type: 'NEXT'}); });
    const question = lessons[1].questions[0];
    partial = engine.transition(lessons[1], partial, {type: 'ANSWER', value: question.option_ids.find(id => id !== question.word_id)});
    engine.saveProgress(lessons[1], partial, () => store);
    const loaded = review.load(lessons, () => store);
    assert.equal(loaded.queue.length, 4); assert.equal(new Set(loaded.queue.map(item => item.key)).size, 4);
    assert.equal(loaded.queue.find(item => item.word.id === 292).question.option_labels['292'], 'do not');
});
test('corrupt, mismatched-revision and invalid-answer lesson records do not create review words', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0]);
    const raw = JSON.parse(store.getItem(engine.storageKey(lessons[0]))); raw.revision++;
    store.setItem(engine.storageKey(lessons[0]), JSON.stringify(raw));
    store.setItem(engine.storageKey(lessons[1]), '{bad json');
    assert.equal(review.load(lessons, () => store).queue.length, 0);
});
test('a session contains at most five questions and cannot be silently replaced', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0, 1, 2, 3, 4]); saveAttempt(store, lessons[1], [0, 1]);
    let state = act(store, review.load(lessons, () => store).state, {type: 'START'});
    assert.equal(state.session.items.length, 5);
    const saved = JSON.stringify(state);
    assert.equal(JSON.stringify(act(store, state, {type: 'START'})), saved);
    assert.equal(JSON.stringify(act(store, state, {type: 'NEXT'})), saved);
    assert.equal(JSON.stringify(act(store, state, {type: 'ANSWER', value: 999})), saved);
});
test('a correct answer clears only that word and cannot be overwritten by another click', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0, 1]);
    let state = act(store, review.load(lessons, () => store).state, {type: 'START'});
    const item = itemFor(store, state);
    state = act(store, state, {type: 'ANSWER', value: item.question.word_id});
    assert.equal(review.view(lessons, state, () => store).queue.length, 1);
    const saved = JSON.stringify(state);
    state = act(store, state, {type: 'ANSWER', value: item.question.option_ids.find(id => id !== item.question.word_id)});
    assert.equal(JSON.stringify(state), saved);
});
test('incorrect reviews remain due and move behind unseen words for the next session', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0, 1, 2, 3, 4]); saveAttempt(store, lessons[1], [0]);
    let state = act(store, review.load(lessons, () => store).state, {type: 'START'});
    const previous = state.session.items[0].key;
    state = finish(store, state, true);
    assert.equal(review.load(lessons, () => store).queue.length, 6);
    state = act(store, state, {type: 'START'});
    assert.equal(state.session.items[0].key, lessons[1].id + '/' + lessons[1].questions[0].word_id);
    assert.notEqual(state.session.items[0].key, previous);
});
test('an answered question resumes with its feedback and saved position intact', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0, 1]);
    let state = act(store, review.load(lessons, () => store).state, {type: 'START'});
    state = act(store, state, {type: 'ANSWER', value: itemFor(store, state).question.word_id});
    review.save('elementary', state, () => store);
    const restored = review.load(lessons, () => store).state;
    assert.deepEqual(restored.session, state.session);
    assert.equal(restored.session.answers.length, 1); assert.equal(restored.session.position, 0);
});
test('fewer than five remaining words make a shorter session and finishing clears the list', () => {
    const store = storage(); saveAttempt(store, lessons[0], [1, 3]);
    let state = act(store, review.load(lessons, () => store).state, {type: 'START'});
    assert.equal(state.session.items.length, 2);
    state = finish(store, state);
    assert.equal(state.session.done, true); assert.equal(review.load(lessons, () => store).queue.length, 0);
});
test('all lesson records and original scores remain byte-for-byte unchanged', () => {
    const store = storage(); lessons.forEach(lesson => saveAttempt(store, lesson, [0]));
    const previous = lessons.map(lesson => store.getItem(engine.storageKey(lesson)));
    const state = act(store, review.load(lessons, () => store).state, {type: 'START'}); finish(store, state);
    lessons.forEach((lesson, index) => {
        assert.equal(store.getItem(engine.storageKey(lesson)), previous[index]);
        assert.equal(engine.score(lesson, engine.loadProgress(lesson, () => store).state), 4);
    });
});
test('explicitly restarting a lesson makes a repeated missed answer due again', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0]);
    finish(store, act(store, review.load(lessons, () => store).state, {type: 'START'}));
    assert.equal(review.load(lessons, () => store).queue.length, 0);
    review.markRestart(lessons[0], () => store);
    saveAttempt(store, lessons[0], [0]);
    assert.equal(review.load(lessons, () => store).queue.length, 1);
    assert.equal(review.load(lessons, () => store).state.session, null);
});
test('changed source answers invalidate an old session without changing any lesson', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0]);
    const state = act(store, review.load(lessons, () => store).state, {type: 'START'});
    review.save('elementary', state, () => store); saveAttempt(store, lessons[0], []);
    const savedLesson = store.getItem(engine.storageKey(lessons[0]));
    const loaded = review.load(lessons, () => store);
    assert.equal(loaded.reset, true); assert.equal(loaded.state.session, null); assert.equal(loaded.queue.length, 0);
    assert.equal(store.getItem(engine.storageKey(lessons[0])), savedLesson);
});
test('malformed review history and impossible sessions reset without touching lesson progress', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0]);
    store.setItem(review.storageKey('elementary'), '{broken');
    assert.equal(review.load(lessons, () => store).reset, true);
    assert.equal(review.load(lessons, () => store).queue.length, 1);
    let state = act(store, review.load(lessons, () => store).state, {type: 'START'});
    state.session.position = 99; review.save('elementary', state, () => store);
    assert.equal(review.load(lessons, () => store).state.session, null);
});
test('blocked reads and quota failures return useful availability and save results', () => {
    const blocked = {getItem() { throw new Error('Blocked'); }, setItem() { throw new Error('Blocked'); }};
    assert.equal(review.load(lessons, () => blocked).available, false);
    assert.equal(review.markRestart(lessons[0], () => blocked), false);
    assert.equal(review.save('elementary', {}, () => blocked), false);
    const store = storage(); saveAttempt(store, lessons[0], [0]);
    const readonly = {getItem: store.getItem, setItem() { throw new Error('Quota'); }};
    const state = act(readonly, review.load(lessons, () => readonly).state, {type: 'START'});
    assert.equal(review.save('elementary', state, () => readonly), false);
    assert.equal(review.view(lessons, state, () => readonly).queue.length, 1);
});
console.log(count + ' review state checks passed.');
