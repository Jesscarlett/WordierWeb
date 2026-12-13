// Run with: node tests/learn/test_set_review_state.js
const assert = require('assert').strict;
const fs = require('fs');
const path = require('path');
const mixed = require('../../static/learn/set_review_state');
const tricky = require('../../static/learn/review_state');
const {lessons, storage, saveAttempt, engine} = require('./review_test_helpers');
const groups = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data/elementary_lessons.json'), 'utf8')).sets;
function group(index) {
    return {set: {id: groups[index].id, collection_id: 'elementary'}, members: lessons.filter(lesson => groups[index].lesson_ids.includes(lesson.id))};
}
function start(set, members, store) {
    return mixed.transition(members, mixed.load(set, members, () => store).state, {type: 'START'}, () => 0.5);
}
function finish(members, state, wrongCount = 0) {
    while (!state.session.done) {
        const item = mixed.findItem(members, state.session.items[state.session.position]);
        const answer = state.session.position < wrongCount ? item.question.option_ids.find(id => id !== item.question.word_id) : item.question.word_id;
        state = mixed.transition(members, state, {type: 'ANSWER', value: answer});
        state = mixed.transition(members, state, {type: 'NEXT'});
    }
    return state;
}
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
test('all twenty sets get ten unique questions with two from each lesson', () => {
    groups.forEach((unused, index) => {
        const {set, members} = group(index), state = start(set, members, storage());
        assert.equal(state.session.items.length, 10);
        assert.equal(new Set(state.session.items.map(ref => ref.wordId)).size, 10);
        members.forEach(lesson => assert.equal(state.session.items.filter(ref => ref.lessonId === lesson.id).length, 2));
        for (let i = 1; i < 10; i++) assert.notEqual(state.session.items[i].lessonId, state.session.items[i - 1].lessonId);
    });
});
test('three completed sessions cover every one of the set’s twenty-five targets', () => {
    groups.forEach((unused, index) => {
        const {set, members} = group(index), store = storage(), seen = new Set();
        let state = mixed.load(set, members, () => store).state;
        for (let round = 0; round < 3; round++) {
            state = mixed.transition(members, state, {type: 'START'}, () => 0.4);
            state.session.items.forEach(ref => seen.add(ref.wordId));
            state = finish(members, state);
        }
        assert.equal(seen.size, 25); assert.equal(state.completed, 3);
    });
});
test('a question cannot be skipped, answered with a foreign choice, or answered twice', () => {
    const {set, members} = group(0), store = storage(); let state = start(set, members, store);
    const before = JSON.stringify(state);
    assert.equal(JSON.stringify(mixed.transition(members, state, {type: 'NEXT'})), before);
    assert.equal(JSON.stringify(mixed.transition(members, state, {type: 'ANSWER', value: 999})), before);
    const item = mixed.findItem(members, state.session.items[0]);
    state = mixed.transition(members, state, {type: 'ANSWER', value: item.question.word_id});
    const answered = JSON.stringify(state);
    assert.equal(JSON.stringify(mixed.transition(members, state, {type: 'ANSWER', value: item.question.option_ids[0]})), answered);
    assert.equal(JSON.stringify(mixed.transition(members, state, {type: 'START'})), answered);
});
test('an answered question restores the exact selection and unfinished session', () => {
    const {set, members} = group(19), store = storage(); let state = start(set, members, store);
    state = mixed.transition(members, state, {type: 'ANSWER', value: mixed.findItem(members, state.session.items[0]).question.word_id});
    mixed.save(set, state, () => store);
    assert.deepEqual(mixed.load(set, members, () => store).state, state);
});
test('completion records last and best scores once, and later practice keeps the best', () => {
    const {set, members} = group(0), store = storage(); let state = finish(members, start(set, members, store), 2);
    assert.equal(state.last, 8); assert.equal(state.best, 8); assert.equal(state.completed, 1);
    state = mixed.transition(members, state, {type: 'NEXT'}); assert.equal(state.completed, 1);
    state = finish(members, mixed.transition(members, state, {type: 'START'}), 5);
    assert.equal(state.last, 5); assert.equal(state.best, 8); assert.equal(state.completed, 2);
    mixed.save(set, state, () => store); assert.deepEqual(mixed.load(set, members, () => store).state, state);
});
test('review history is isolated by set and collection', () => {
    const a = group(0), b = group(1), store = storage();
    mixed.save(a.set, finish(a.members, start(a.set, a.members, store)), () => store);
    assert.equal(mixed.load(b.set, b.members, () => store).state.completed, 0);
    assert.notEqual(mixed.storageKey(a.set), mixed.storageKey({id: a.set.id, collection_id: 'other'}));
});
test('mixed review never changes any lesson attempt or tricky-word history', () => {
    const store = storage(); lessons.forEach(lesson => saveAttempt(store, lesson, [0]));
    let history = tricky.transition(lessons, tricky.load(lessons, () => store).state, {type: 'START'}, () => store);
    tricky.save('elementary', history, () => store);
    const snapshots = Object.assign({}, store.values), {set, members} = group(19);
    mixed.save(set, finish(members, start(set, members, store), 3), () => store);
    Object.keys(snapshots).forEach(key => assert.equal(store.getItem(key), snapshots[key]));
    lessons.forEach(lesson => assert.equal(engine.score(lesson, engine.loadProgress(lesson, () => store).state), 4));
});
test('malformed histories, missing targets and invalid session answers are rejected safely', () => {
    const {set, members} = group(0), store = storage();
    store.setItem(mixed.storageKey(set), '{broken'); assert.equal(mixed.load(set, members, () => store).reset, true);
    const valid = start(set, members, storage());
    for (const change of [state => { state.session.items[0].wordId = 500; }, state => { state.session.answers = [999]; },
        state => { state.session.position = 99; }, state => { state.order[members[0].id] = [1]; },
        state => { state.best = 10; }]) {
        const bad = JSON.parse(JSON.stringify(valid)); change(bad); mixed.save(set, bad, () => store);
        const loaded = mixed.load(set, members, () => store);
        assert.equal(loaded.reset, true); assert.equal(loaded.state.session, null);
    }
});
test('a content revision resets only that set’s mixed review', () => {
    const {set, members} = group(0), store = storage(); mixed.save(set, start(set, members, store), () => store);
    const changed = JSON.parse(JSON.stringify(members)); changed[0].revision++;
    const loaded = mixed.load(set, changed, () => store);
    assert.equal(loaded.reset, true); assert.equal(loaded.state.session, null);
});
test('blocked storage still permits an in-memory review', () => {
    const {set, members} = group(0), blocked = {getItem() { throw Error('Blocked'); }, setItem() { throw Error('Blocked'); }};
    const loaded = mixed.load(set, members, () => blocked); assert.equal(loaded.available, false);
    const state = finish(members, mixed.transition(members, loaded.state, {type: 'START'}));
    assert.equal(state.last, 10); assert.equal(mixed.save(set, state, () => blocked), false);
});
console.log(count + ' mixed review state checks passed.');
