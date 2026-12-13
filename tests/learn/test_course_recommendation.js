// Run with: node tests/learn/test_course_recommendation.js
const assert = require('assert').strict;
const recommendation = require('../../static/learn/course_recommendation');
const mixed = require('../../static/learn/set_review_state');
const review = require('../../static/learn/review_state');
const {lessons, storage, saveAttempt, engine} = require('./review_test_helpers');
function next(store) { return recommendation.recommend(lessons, engine.getCourseProgress(lessons, () => store), () => store); }
function saveMixed(store, index, complete = false) {
    const members = lessons.slice(index * 5, index * 5 + 5), set = {id: members[0].set_id, collection_id: 'elementary'};
    let state = mixed.transition(members, mixed.load(set, members, () => store).state, {type: 'START'});
    if (complete) while (!state.session.done) {
        state = mixed.transition(members, state, {type: 'ANSWER', value: state.session.items[state.session.position].wordId});
        state = mixed.transition(members, state, {type: 'NEXT'});
    }
    mixed.save(set, state, () => store);
}
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
test('new learners are pointed to their first lesson', () => {
    const result = next(storage()); assert.equal(result.label, 'Start lesson 1'); assert.equal(result.href, lessons[0].url);
});
test('an unfinished lesson remains the recommended action before other practice', () => {
    const store = storage(); saveMixed(store, 0);
    const target = lessons[6], state = engine.transition(target, engine.createState(target), {type: 'NEXT'});
    engine.saveProgress(target, state, () => store);
    assert.equal(next(store).label, 'Continue lesson 7');
});
test('an unfinished tricky-word review resumes even after its final answer cleared the queue', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0]);
    let state = review.transition(lessons, review.load(lessons, () => store).state, {type: 'START'}, () => store);
    state = review.transition(lessons, state, {type: 'ANSWER', value: lessons[0].questions[0].word_id}, () => store);
    review.save('elementary', state, () => store);
    assert.equal(review.load(lessons, () => store).queue.length, 0);
    assert.equal(next(store).label, 'Continue tricky-word review');
});
test('an unfinished mixed review is recommended before starting a new lesson', () => {
    const store = storage(); saveMixed(store, 3);
    assert.equal(next(store).label, 'Continue Set 4 review');
    assert.equal(next(store).href, '/learn/elementary/sets/the-world-around-us/review/');
});
test('missed answers are recommended for practice after a lesson finishes', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0]);
    assert.equal(next(store).label, 'Review 1 tricky word');
});
test('a fully completed set leads into its first mixed review', () => {
    const store = storage(); lessons.slice(0, 5).forEach(lesson => saveAttempt(store, lesson));
    assert.equal(next(store).label, 'Review Set 1');
    saveMixed(store, 0, true); assert.equal(next(store).label, 'Start lesson 6');
});
test('finishing all lessons and set reviews offers a choice of practice without changing results', () => {
    const store = storage(); lessons.forEach(lesson => saveAttempt(store, lesson));
    for (let index = 0; index < 20; index++) saveMixed(store, index, true);
    const before = JSON.stringify(store.values), result = next(store);
    assert.equal(result.label, 'Choose a set to practise'); assert.equal(result.href, '#lesson-list');
    assert.equal(JSON.stringify(store.values), before);
});
console.log(count + ' course recommendation checks passed.');
