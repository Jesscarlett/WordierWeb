// Run with: node tests/learn/test_progress_backup_state.js
const assert = require('assert').strict;
const backup = require('../../static/learn/progress_backup_state');
const mixed = require('../../static/learn/set_review_state');
const tricky = require('../../static/learn/review_state');
const {lessons, storage, saveAttempt, engine} = require('./review_test_helpers');
function store() { const value = storage(); value.removeItem = key => { delete value.values[key]; }; return value; }
function encode(value) { return JSON.stringify(value); }
function snapshot(value) { return JSON.stringify(value.values); }
function seed() {
    const source = store();
    lessons.forEach((lesson, index) => saveAttempt(source, lesson, [index % 5]));
    let partial = engine.createState(lessons[3]);
    partial = engine.transition(lessons[3], partial, {type: 'NEXT'});
    engine.saveProgress(lessons[3], partial, () => source);
    tricky.markRestart(lessons[0], () => source);
    const members = lessons.slice(95, 100), set = {collection_id: 'elementary', id: members[0].set_id};
    let state = mixed.transition(members, mixed.load(set, members, () => source).state, {type: 'START'}, () => 0.4);
    const question = mixed.findItem(members, state.session.items[0]).question;
    state = mixed.transition(members, state, {type: 'ANSWER', value: question.option_ids.find(id => id !== question.word_id)});
    mixed.save(set, state, () => source);
    let history = tricky.transition(lessons, tricky.load(lessons, () => source).state, {type: 'START'}, () => source);
    const item = tricky.view(lessons, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(lessons, history, {type: 'ANSWER', value: item.word.id}, () => source);
    tricky.save('elementary', history, () => source);
    return {source, set, members};
}
function file(source) { return encode(backup.capture(lessons, () => source, new Date('2026-12-08T01:00:00Z')).bundle); }
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
test('export includes only Learn progress and makes no changes to browser storage', () => {
    const {source} = seed(); source.setItem('other-app-token', 'private');
    const before = snapshot(source), result = backup.capture(lessons, () => source);
    assert.equal(result.summary.completedLessons, 99); assert.equal(result.summary.inProgressLessons, 1);
    assert.equal(result.summary.mixedSets, 1); assert.equal(result.summary.trickyHistory, true);
    assert.equal(result.bundle.records.some(record => record.key === 'other-app-token'), false);
    assert.equal(snapshot(source), before);
});
test('preview validates and describes a backup without writing anything', () => {
    const {source} = seed(), target = store(); saveAttempt(target, lessons[0]);
    const before = snapshot(target), plan = backup.prepare(lessons, file(source), () => target);
    assert.equal(plan.summary.completedLessons, 99); assert.equal(plan.current.completedLessons, 1);
    assert.equal(snapshot(target), before);
});
test('cross-browser restoration preserves lesson scores, positions, reviews and cleared mistakes', () => {
    const {source, set, members} = seed(), target = store(); target.setItem('other-app-token', 'keep');
    const plan = backup.prepare(lessons, file(source), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    lessons.forEach(lesson => assert.deepEqual(engine.loadProgress(lesson, () => target).state, engine.loadProgress(lesson, () => source).state));
    assert.deepEqual(mixed.load(set, members, () => target).state, mixed.load(set, members, () => source).state);
    assert.deepEqual(tricky.load(lessons, () => target).state, tricky.load(lessons, () => source).state);
    assert.deepEqual(tricky.load(lessons, () => target).queue.map(item => item.key), tricky.load(lessons, () => source).queue.map(item => item.key));
    assert.equal(target.getItem('other-app-token'), 'keep');
});
test('confirmed restoration replaces only recognised Learn keys, including records absent from the backup', () => {
    const source = store(), target = store(); saveAttempt(source, lessons[0], [0]); saveAttempt(target, lessons[1]);
    tricky.markRestart(lessons[1], () => target); target.setItem('unrelated.setting', 'keep');
    const result = backup.restore(lessons, backup.prepare(lessons, file(source), () => target), () => target);
    assert.equal(result.ok, true); assert.equal(target.getItem(engine.storageKey(lessons[1])), null);
    assert.equal(target.getItem(tricky.epochKey(lessons[1])), null); assert.equal(target.getItem('unrelated.setting'), 'keep');
});
test('wrong collection, unknown keys, duplicates, malformed JSON and oversized files are rejected without writes', () => {
    const source = store(), target = store(); saveAttempt(source, lessons[0]); saveAttempt(target, lessons[1]);
    const valid = JSON.parse(file(source)), before = snapshot(target);
    for (const change of [value => { value.collectionId = 'other'; }, value => { value.version = 99; },
        value => { value.records.push({key: 'other-app-token', value: 'overwrite'}); },
        value => { value.records.push(value.records[0]); }, value => { value.records[0].value = '{bad'; }]) {
        const broken = JSON.parse(encode(valid)); change(broken);
        assert.throws(() => backup.prepare(lessons, encode(broken), () => target));
        assert.equal(snapshot(target), before);
    }
    assert.throws(() => backup.prepare(lessons, '{broken', () => target));
    assert.throws(() => backup.prepare(lessons, ' '.repeat(backup.MAX_SIZE + 1), () => target));
    assert.equal(snapshot(target), before);
});
test('changes in another tab after preview prevent all restore writes', () => {
    const source = store(), target = store(); saveAttempt(source, lessons[0]);
    const plan = backup.prepare(lessons, file(source), () => target);
    saveAttempt(target, lessons[1]); const before = snapshot(target);
    const result = backup.restore(lessons, plan, () => target);
    assert.equal(result.ok, false); assert.equal(result.changed, true); assert.equal(snapshot(target), before);
});
test('a failed write rolls earlier changes back and retains unrelated data', () => {
    const source = store(), target = store(); saveAttempt(source, lessons[0], [0]); saveAttempt(source, lessons[1]);
    saveAttempt(target, lessons[0]); target.setItem('other-setting', 'keep'); const before = snapshot(target);
    const plan = backup.prepare(lessons, file(source), () => target); let writes = 0;
    const flaky = {getItem: target.getItem, removeItem: target.removeItem, setItem(key, value) {
        if (++writes === 2) throw Error('Quota'); target.setItem(key, value);
    }};
    const result = backup.restore(lessons, plan, () => flaky);
    assert.equal(result.ok, false); assert.equal(result.rolledBack, true); assert.equal(snapshot(target), before);
});
test('failure while removing old progress also rolls the restore back', () => {
    const source = store(), target = store(); saveAttempt(source, lessons[0]); saveAttempt(target, lessons[1]); saveAttempt(target, lessons[2]);
    const before = snapshot(target), plan = backup.prepare(lessons, file(source), () => target); let removals = 0;
    const flaky = {getItem: target.getItem, setItem: target.setItem, removeItem(key) {
        if (++removals === 2) throw Error('Blocked'); target.removeItem(key);
    }};
    const result = backup.restore(lessons, plan, () => flaky);
    assert.equal(result.ok, false); assert.equal(result.rolledBack, true);
    assert.deepEqual(target.values, JSON.parse(before));
});
test('permanent storage failure reports incomplete recovery instead of success', () => {
    const source = store(), target = store(); saveAttempt(source, lessons[0], [0]); saveAttempt(source, lessons[1]); saveAttempt(target, lessons[0]);
    const plan = backup.prepare(lessons, file(source), () => target); let writes = 0;
    const broken = {getItem: target.getItem, setItem(key, value) {
        if (++writes >= 2) throw Error('Storage unavailable'); target.setItem(key, value);
    }, removeItem() { throw Error('Storage unavailable'); }};
    const result = backup.restore(lessons, plan, () => broken);
    assert.equal(result.ok, false); assert.equal(result.rolledBack, false); assert.ok(result.message.includes('some changes may remain'));
});
test('outdated review sessions are explained while their valid review history is retained', () => {
    const {source} = seed(); saveAttempt(source, lessons[0], []);
    const result = backup.capture(lessons, () => source);
    assert.ok(result.warnings.length > 0); assert.equal(result.summary.trickyHistory, true);
    const target = store(), plan = backup.prepare(lessons, encode(result.bundle), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    assert.equal(tricky.load(lessons, () => target).state.session, null);
});
test('invalid existing records are omitted with a warning while valid progress still exports', () => {
    const source = store(); source.setItem(engine.storageKey(lessons[0]), '{broken'); saveAttempt(source, lessons[1]);
    const result = backup.capture(lessons, () => source);
    assert.equal(result.summary.completedLessons, 1); assert.equal(result.warnings.length, 1);
});
test('blocked reads and empty imports cannot erase any saved progress', () => {
    const blocked = {getItem() { throw Error('Blocked'); }};
    assert.throws(() => backup.capture(lessons, () => blocked), /cannot be read/);
    const target = store(), empty = backup.capture(lessons, () => target).bundle;
    assert.throws(() => backup.prepare(lessons, encode(empty), () => target), /no saved progress/);
});
console.log(count + ' progress backup checks passed.');
