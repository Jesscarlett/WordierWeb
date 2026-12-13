// Run with: node tests/learn/test_combined_review.js
const assert = require('assert').strict;
const review = require('../../static/learn/review_state');
const mixed = require('../../static/learn/set_review_state');
const {lessons, storage, saveAttempt, engine} = require('./review_test_helpers');
function prepare(store, index = 0) {
    const members = lessons.slice(index * 5, index * 5 + 5), set = {id: members[0].set_id, collection_id: 'elementary'};
    const state = mixed.transition(members, mixed.load(set, members, () => store).state, {type: 'START'}, () => 0.4);
    return {members, set, state};
}
function complete(store, context, wrongIds = []) {
    let state = context.state;
    while (!state.session.done) {
        const item = mixed.findItem(context.members, state.session.items[state.session.position]);
        state = mixed.transition(context.members, state, {type: 'ANSWER', value: wrongIds.includes(item.word.id) ?
            item.question.option_ids.find(id => id !== item.word.id) : item.word.id});
        state = mixed.transition(context.members, state, {type: 'NEXT'});
    }
    mixed.save(context.set, state, () => store); return state;
}
function clearTricky(store) {
    let state = review.transition(lessons, review.load(lessons, () => store).state, {type: 'START'}, () => store);
    while (state.session && !state.session.done) {
        const ref = state.session.items[state.session.position];
        const item = review.view(lessons, state, () => store).items.find(item => item.key === ref.key);
        state = review.transition(lessons, state, {type: 'ANSWER', value: item.word.id}, () => store);
        state = review.transition(lessons, state, {type: 'NEXT'}, () => store);
    }
    review.save('elementary', state, () => store);
    return state;
}
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
test('a mixed-review mistake enters tricky words without requiring a completed lesson', () => {
    const store = storage(), context = prepare(store), ref = context.state.session.items[0];
    complete(store, context, [ref.wordId]);
    const loaded = review.load(lessons, () => store);
    assert.equal(loaded.queue.length, 1); assert.equal(loaded.queue[0].word.id, ref.wordId);
    assert.equal(loaded.queue[0].origins[0].key.startsWith('mixed/'), true);
});
test('the same word missed in both activities is one review question with both origins', () => {
    const store = storage(), context = prepare(store), ref = context.state.session.items[0];
    const lesson = lessons.find(lesson => lesson.id === ref.lessonId);
    saveAttempt(store, lesson, [lesson.questions.findIndex(question => question.word_id === ref.wordId)]);
    complete(store, context, [ref.wordId]);
    const loaded = review.load(lessons, () => store);
    assert.equal(loaded.queue.length, 1); assert.equal(loaded.queue[0].origins.length, 2);
    const lessonBefore = store.getItem(engine.storageKey(lesson)), mixedBefore = store.getItem(mixed.storageKey(context.set));
    clearTricky(store);
    assert.equal(review.load(lessons, () => store).queue.length, 0);
    assert.equal(store.getItem(engine.storageKey(lesson)), lessonBefore);
    assert.equal(store.getItem(mixed.storageKey(context.set)), mixedBefore);
    assert.equal(mixed.load(context.set, context.members, () => store).state.last, 9);
});
test('starting a later mixed review does not discard older unresolved mistakes', () => {
    const store = storage(), first = prepare(store), id = first.state.session.items[0].wordId;
    complete(store, first, [id]);
    complete(store, prepare(store));
    assert.ok(review.load(lessons, () => store).queue.some(item => item.word.id === id));
});
test('a later correct mixed answer clears that mixed source without reviving a reviewed lesson mistake', () => {
    const store = storage(), first = prepare(store), ref = first.state.session.items[0];
    const lesson = lessons.find(lesson => lesson.id === ref.lessonId);
    saveAttempt(store, lesson, [lesson.questions.findIndex(question => question.word_id === ref.wordId)]);
    clearTricky(store);
    const history = store.getItem(review.storageKey('elementary'));
    complete(store, first, [ref.wordId]); assert.equal(review.load(lessons, () => store).queue.length, 1);
    complete(store, prepare(store)); complete(store, prepare(store));
    assert.equal(review.load(lessons, () => store).queue.length, 0);
    assert.equal(store.getItem(review.storageKey('elementary')), history);
});
test('missing the same word again after successful tricky-word practice reactivates it', () => {
    const store = storage(), first = prepare(store), id = first.state.session.items[0].wordId;
    complete(store, first, [id]); clearTricky(store);
    assert.equal(review.load(lessons, () => store).queue.length, 0);
    complete(store, prepare(store)); complete(store, prepare(store), [id]);
    assert.equal(review.load(lessons, () => store).queue.length, 1);
});
test('legacy mixed-review results import their available mistakes without rewriting stored results', () => {
    const store = storage(), context = prepare(store), id = context.state.session.items[0].wordId;
    const legacy = complete(store, context, [id]); delete legacy.mistakes; delete legacy.mistakeSequence;
    mixed.save(context.set, legacy, () => store); const original = store.getItem(mixed.storageKey(context.set));
    const loaded = mixed.load(context.set, context.members, () => store);
    assert.equal(loaded.state.last, 9); assert.equal(loaded.state.best, 9);
    assert.deepEqual(loaded.state.session, legacy.session);
    assert.equal(review.load(lessons, () => store).queue[0].word.id, id);
    assert.equal(store.getItem(mixed.storageKey(context.set)), original);
});
test('legacy unfinished mixed reviews keep their current question and answered feedback', () => {
    const store = storage(), context = prepare(store), ref = context.state.session.items[0];
    const question = mixed.findItem(context.members, ref).question;
    const legacy = mixed.transition(context.members, context.state, {type: 'ANSWER', value: question.option_ids.find(id => id !== question.word_id)});
    delete legacy.mistakes; delete legacy.mistakeSequence; mixed.save(context.set, legacy, () => store);
    const loaded = mixed.load(context.set, context.members, () => store);
    assert.deepEqual(loaded.state.session, legacy.session); assert.equal(loaded.reset, false);
    assert.equal(review.load(lessons, () => store).queue.length, 1);
});
test('corrupt mixed mistake records cannot add foreign words or replace valid lesson history', () => {
    const store = storage(), context = prepare(store); saveAttempt(store, lessons[0], [0]);
    const state = complete(store, context); state.mistakes['foreign/500'] = {answer: 1, serial: 1};
    state.mistakes[lessons[0].id + '/68'] = {answer: 999, serial: 1};
    mixed.save(context.set, state, () => store);
    const loaded = review.load(lessons, () => store);
    assert.equal(loaded.queue.length, 1); assert.equal(loaded.queue[0].word.id, 68);
    assert.equal(loaded.queue[0].origins.length, 1);
});
console.log(count + ' combined review checks passed.');
