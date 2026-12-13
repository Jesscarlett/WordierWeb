// Run with: node tests/learn/test_course_isolation.js
// Deliberately reuse lesson, set and word IDs to exercise course boundaries.
const assert = require('assert').strict;
const backup = require('../../static/learn/progress_backup_state');
const mixed = require('../../static/learn/set_review_state');
const tricky = require('../../static/learn/review_state');
const recommendation = require('../../static/learn/course_recommendation');
const {lessons, storage, saveAttempt, engine} = require('./review_test_helpers');
const elementary = lessons.slice(0, 5);
const junior = elementary.map(lesson => ({...lesson, collection_id: 'junior',
    url: lesson.url.replace('/elementary/', '/junior/')}));
function store() { const value = storage(); value.removeItem = key => { delete value.values[key]; }; return value; }
function group(course) { return {id: course[0].set_id, collection_id: course[0].collection_id}; }
function snapshot(value, collection) {
    return JSON.stringify(Object.entries(value.values).filter(([key]) => key.includes('.' + collection + '.') ||
        key === 'wordier.review.v1.' + collection).sort(([a], [b]) => a.localeCompare(b)));
}
function seed(value, course) {
    saveAttempt(value, course[0], [0]);
    tricky.markRestart(course[1], () => value);
    const set = group(course);
    let state = mixed.transition(course, mixed.load(set, course, () => value).state, {type: 'START'}, () => 0.4);
    const question = mixed.findItem(course, state.session.items[0]).question;
    state = mixed.transition(course, state, {type: 'ANSWER', value: question.option_ids.find(id => id !== question.word_id)});
    mixed.save(set, state, () => value);
    let history = tricky.transition(course, tricky.load(course, () => value).state, {type: 'START'}, () => value);
    const item = tricky.view(course, history, () => value).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(course, history, {type: 'ANSWER', value: item.word.id}, () => value);
    tricky.save(course[0].collection_id, history, () => value);
}
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
test('all four storage-key families retain exact Elementary names and separate another course', () => {
    assert.equal(engine.storageKey(elementary[0]), 'wordier.learn.v1.elementary.everyday-actions');
    assert.equal(mixed.storageKey(group(elementary)), 'wordier.set-review.v1.elementary.everyday-foundations');
    assert.equal(tricky.storageKey('elementary'), 'wordier.review.v1.elementary');
    assert.equal(tricky.epochKey(elementary[0]), 'wordier.review.epoch.v1.elementary.everyday-actions');
    assert.notEqual(engine.storageKey(elementary[0]), engine.storageKey(junior[0]));
    assert.notEqual(mixed.storageKey(group(elementary)), mixed.storageKey(group(junior)));
    assert.notEqual(tricky.epochKey(elementary[0]), tricky.epochKey(junior[0]));
});
test('identical lesson IDs keep independent first-try scores and continuing places', () => {
    const value = store(); saveAttempt(value, elementary[0], [0]); saveAttempt(value, junior[0], [0, 1]);
    assert.equal(engine.score(elementary[0], engine.loadProgress(elementary[0], () => value).state), 4);
    assert.equal(engine.score(junior[0], engine.loadProgress(junior[0], () => value).state), 3);
    engine.saveProgress(junior[1], engine.createState(junior[1]), () => value);
    assert.equal(engine.getCourseProgress(junior, () => value).continuing, true);
    assert.equal(engine.getCourseProgress(elementary, () => value).continuing, false);
});
test('mixed reviews, tricky history and restart markers never write to another course', () => {
    const value = store(); seed(value, elementary);
    const before = snapshot(value, 'elementary'); seed(value, junior);
    assert.equal(snapshot(value, 'elementary'), before);
    assert.ok(mixed.load(group(junior), junior, () => value).state.session);
    assert.ok(tricky.load(junior, () => value).state.session);
    assert.ok(tricky.load(elementary, () => value).state.session);
    assert.notEqual(tricky.storageKey('junior'), tricky.storageKey('elementary'));
});
test('backup exports only its selected course and preserves both courses while reading', () => {
    const value = store(); seed(value, elementary); seed(value, junior);
    const before = JSON.stringify(value.values);
    for (const course of [elementary, junior]) {
        const result = backup.capture(course, () => value);
        assert.equal(result.bundle.collectionId, course[0].collection_id);
        assert.ok(result.bundle.records.every(record => record.key.includes('.' + course[0].collection_id + '.') ||
            record.key === tricky.storageKey(course[0].collection_id)));
    }
    assert.equal(JSON.stringify(value.values), before);
});
test('cross-course files and files relabelled to disguise foreign keys are rejected without writes', () => {
    const value = store(); seed(value, elementary); seed(value, junior);
    const before = JSON.stringify(value.values);
    for (const [from, to] of [[elementary, junior], [junior, elementary]]) {
        const file = backup.capture(from, () => value).bundle;
        assert.throws(() => backup.prepare(to, JSON.stringify(file), () => value), /compatible/);
        file.collectionId = to[0].collection_id;
        assert.throws(() => backup.prepare(to, JSON.stringify(file), () => value));
        assert.equal(JSON.stringify(value.values), before);
    }
});
test('restoring Junior preserves every Elementary lesson, review and restart record', () => {
    const source = store(), target = store(); seed(source, junior); seed(target, elementary);
    saveAttempt(target, junior[2]);
    const before = snapshot(target, 'elementary');
    const file = JSON.stringify(backup.capture(junior, () => source).bundle);
    assert.equal(backup.restore(junior, backup.prepare(junior, file, () => target), () => target).ok, true);
    assert.equal(snapshot(target, 'elementary'), before);
    assert.equal(snapshot(target, 'junior'), snapshot(source, 'junior'));
    assert.equal(engine.loadProgress(junior[2], () => target).found, false);
});
test('an Elementary change during a Junior restore preview is preserved', () => {
    const source = store(), target = store(); saveAttempt(source, junior[0]); saveAttempt(target, elementary[0]);
    const file = JSON.stringify(backup.capture(junior, () => source).bundle);
    const plan = backup.prepare(junior, file, () => target);
    saveAttempt(target, elementary[1], [1]); const current = snapshot(target, 'elementary');
    assert.equal(backup.restore(junior, plan, () => target).ok, true);
    assert.equal(snapshot(target, 'elementary'), current);
});
test('course recommendations link to that course even with colliding set IDs', () => {
    const value = store(); seed(value, elementary);
    const initial = recommendation.recommend(junior, engine.getCourseProgress(junior, () => value), () => value);
    assert.equal(initial.href, junior[0].url);
    junior.forEach(lesson => saveAttempt(value, lesson));
    const ready = recommendation.recommend(junior, engine.getCourseProgress(junior, () => value), () => value);
    assert.equal(ready.href, '/learn/junior/sets/everyday-foundations/review/');
});
test('empty or mixed-course lesson arrays cannot create a misleading backup', () => {
    const value = store(); seed(value, elementary); seed(value, junior);
    const before = JSON.stringify(value.values);
    assert.throws(() => backup.capture([], () => value), /published lessons/);
    assert.throws(() => backup.capture([elementary[0], junior[1]], () => value), /one course/);
    assert.equal(JSON.stringify(value.values), before);
});
console.log(count + ' course-isolation checks passed.');
