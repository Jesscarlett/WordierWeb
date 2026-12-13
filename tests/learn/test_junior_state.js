const assert = require('assert').strict;
const path = require('path');
const fs = require('fs');
const engine = require('../../static/learn/lesson_state');
const mixed = require('../../static/learn/set_review_state');
const tricky = require('../../static/learn/review_state');
const backup = require('../../static/learn/progress_backup_state');
const {storage, saveAttempt, lessons: elementary} = require('./review_test_helpers');
const raw = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data/junior_lessons.json'), 'utf8'));
const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data/junior_words.json'), 'utf8'));
const lessons = raw.lessons.map((lesson, index) => ({...lesson, collection_id: 'junior', number: index + 1,
    set_id: raw.sets.find(group => group.lesson_ids.includes(lesson.id)).id, url: '/learn/junior/lessons/' + lesson.id + '/',
    words: lesson.word_ids.map(id => catalog.words.find(word => word.id === id))}));
function store() { const value = storage(); value.removeItem = key => { delete value.values[key]; }; return value; }
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
test('all real Junior lessons complete and resume with their first-try scores intact', () => {
    const value = store();
    lessons.forEach(lesson => {
        saveAttempt(value, lesson, [0]);
        const loaded = engine.loadProgress(lesson, () => value);
        assert.equal(loaded.state.stage, 'results');
        assert.equal(engine.score(lesson, loaded.state), 4);
    });
    assert.equal(engine.getCourseProgress(lessons, () => value).completed, 120);
    assert.equal(tricky.load(lessons, () => value).queue.length, 120);
});
test('the real mixed set draws ten questions with two from each published lesson', () => {
    const members = lessons.slice(0, 5);
    const set = {...raw.sets[0], collection_id: 'junior'};
    const value = store();
    let state = mixed.transition(members, mixed.load(set, members, () => value).state, {type: 'START'}, () => 0.4);
    assert.equal(state.session.items.length, 10);
    members.forEach(lesson => assert.equal(state.session.items.filter(item => item.lessonId === lesson.id).length, 2));
    while (!state.session.done) {
        const item = mixed.findItem(members, state.session.items[state.session.position]);
        if (item.question.option_labels) item.question.option_ids.forEach(id => assert.ok(item.question.option_labels[id]));
        state = mixed.transition(members, state, {type: 'ANSWER', value: item.question.word_id});
        state = mixed.transition(members, state, {type: 'NEXT'});
    }
    assert.equal(state.last, 10);
});
test('real Junior progress backs up and restores while preserving existing Elementary results', () => {
    const source = store(), target = store();
    lessons.forEach(lesson => saveAttempt(source, lesson, [1]));
    saveAttempt(target, elementary[0], [0]);
    const key = engine.storageKey(elementary[0]), previous = target.getItem(key);
    const bundle = backup.capture(lessons, () => source).bundle;
    assert.equal(bundle.collectionId, 'junior');
    const plan = backup.prepare(lessons, JSON.stringify(bundle), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    assert.equal(target.getItem(key), previous);
    assert.equal(engine.getCourseProgress(lessons, () => target).completed, 120);
    assert.equal(tricky.load(lessons, () => target).queue.length, 120);
});
test('meaning choices keep the intended answer IDs and distinct displayed alternatives', () => {
    const lesson = lessons[4];
    assert.equal(lesson.practice_mode, 'sentence_patterns');
    lesson.questions.forEach(question => {
        assert.ok(question.option_ids.includes(question.word_id));
        assert.ok(question.option_labels[question.word_id]);
        assert.equal(new Set(question.option_ids.map(id => question.option_labels[id])).size, 3);
    });
});
test('every Junior set can complete and resume its own mixed review', () => {
    const value = store();
    raw.sets.forEach(group => {
        const set = {...group, collection_id: 'junior'};
        const members = lessons.filter(lesson => group.lesson_ids.includes(lesson.id));
        let state = mixed.transition(members, mixed.load(set, members, () => value).state, {type: 'START'}, () => 0.37);
        members.forEach(lesson => assert.equal(state.session.items.filter(ref => ref.lessonId === lesson.id).length, 2));
        while (!state.session.done) {
            const item = mixed.findItem(members, state.session.items[state.session.position]);
            state = mixed.transition(members, state, {type: 'ANSWER', value: item.word.id});
            state = mixed.transition(members, state, {type: 'NEXT'});
        }
        mixed.save(set, state, () => value);
        assert.deepEqual(mixed.load(set, members, () => value).state, state);
        assert.equal(state.last, 10);
    });
    assert.equal(backup.capture(lessons, () => value).summary.mixedSets, 24);
});
test('expanding from the original first set retains results, saved places, mixed and tricky sessions and old backups', () => {
    const first = lessons.slice(0, 5), source = store(), target = store();
    saveAttempt(source, first[0], [0]);
    let partial = engine.transition(first[1], engine.createState(first[1]), {type: 'NEXT'});
    engine.saveProgress(first[1], partial, () => source);
    const set = {...raw.sets[0], collection_id: 'junior'};
    let mixedState = mixed.transition(first, mixed.load(set, first, () => source).state, {type: 'START'}, () => 0.4);
    mixedState = mixed.transition(first, mixedState, {type: 'ANSWER', value: mixedState.session.items[0].wordId});
    mixed.save(set, mixedState, () => source);
    let history = tricky.transition(first, tricky.load(first, () => source).state, {type: 'START'}, () => source);
    const item = tricky.view(first, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(first, history, {type: 'ANSWER', value: item.word.id}, () => source);
    tricky.save('junior', history, () => source);
    const before = JSON.stringify(source.values);
    const bundle = backup.capture(first, () => source).bundle;
    assert.deepEqual(tricky.load(lessons, () => source).state, history);
    assert.deepEqual(mixed.load(set, lessons.slice(0, 5), () => source).state, mixedState);
    assert.deepEqual(engine.loadProgress(lessons[1], () => source).state, partial);
    assert.equal(engine.score(lessons[0], engine.loadProgress(lessons[0], () => source).state), 4);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    const elementaryKey = engine.storageKey(elementary[0]), elementaryBefore = target.getItem(elementaryKey);
    const plan = backup.prepare(lessons, JSON.stringify(bundle), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    assert.deepEqual(tricky.load(lessons, () => target).state, history);
    assert.deepEqual(engine.loadProgress(lessons[1], () => target).state, partial);
    assert.deepEqual(mixed.load(set, first, () => target).state, mixedState);
    assert.equal(target.getItem(elementaryKey), elementaryBefore);
    assert.equal(engine.getCourseProgress(lessons, () => target).completed, 1);
});
console.log(count + ' real Junior state checks passed.');
