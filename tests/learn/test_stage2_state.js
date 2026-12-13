const assert = require('assert').strict;
const fs = require('fs');
const path = require('path');
const engine = require('../../static/learn/lesson_state');
const mixed = require('../../static/learn/set_review_state');
const tricky = require('../../static/learn/review_state');
const backup = require('../../static/learn/progress_backup_state');
const {storage, saveAttempt, lessons: elementary} = require('./review_test_helpers');
function json(file) { return JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data', file), 'utf8')); }
function hydrate(raw, catalog) {
    return raw.lessons.map((lesson, index) => ({...lesson, number:index + 1, collection_id:raw.id,
        set_id:raw.sets.find(group => group.lesson_ids.includes(lesson.id)).id,
        url:'/learn/' + raw.id + '/lessons/' + lesson.id + '/',
        words:lesson.word_ids.map(id => catalog.words.find(word => word.id === id))}));
}
const raw = json('stage2_lessons.json');
const lessons = hydrate(raw, json('stage2_teaching_words.json'));
const junior = hydrate(json('junior_lessons.json'), json('junior_words.json'));
const set = {...raw.sets[0], collection_id:'stage-2'};
function store() { const value = storage(); value.removeItem = key => { delete value.values[key]; }; return value; }
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
test('all published Stage 2 lessons resume with first-try scores and independent tricky words', () => {
    const value = store();
    lessons.forEach(lesson => {
        saveAttempt(value, lesson, [0]);
        const state = engine.loadProgress(lesson, () => value).state;
        assert.equal(state.stage, 'results');
        assert.equal(engine.score(lesson, state), 4);
    });
    assert.equal(engine.getCourseProgress(lessons, () => value).completed, 140);
    assert.equal(tricky.load(lessons, () => value).queue.length, 140);
    assert.equal(engine.getCourseProgress(junior, () => value).completed, 0);
    assert.equal(engine.getCourseProgress(elementary, () => value).completed, 0);
});
test('each real mixed review draws two questions per lesson and resumes within its own set', () => {
    const value = store();
    raw.sets.forEach(group => {
        const current = {...group, collection_id:'stage-2'};
        const members = lessons.filter(lesson => group.lesson_ids.includes(lesson.id));
        let state = mixed.transition(members, mixed.load(current, members, () => value).state, {type:'START'}, () => 0.4);
        assert.equal(state.session.items.length, 10);
        members.forEach(lesson => assert.equal(state.session.items.filter(item => item.lessonId === lesson.id).length, 2));
        const first = mixed.findItem(members, state.session.items[0]);
        state = mixed.transition(members, state, {type:'ANSWER', value:first.question.word_id});
        state = mixed.transition(members, state, {type:'NEXT'});
        mixed.save(current, state, () => value);
        assert.deepEqual(mixed.load(current, members, () => value).state, state);
        while (!state.session.done) {
            const item = mixed.findItem(members, state.session.items[state.session.position]);
            assert.equal(new Set(Object.values(item.question.option_labels)).size, 3);
            state = mixed.transition(members, state, {type:'ANSWER', value:item.question.word_id});
            state = mixed.transition(members, state, {type:'NEXT'});
        }
        assert.equal(state.last, 10);
    });
});
test('Stage 2 backups restore saved places and results without altering either earlier course', () => {
    const source = store(), target = store();
    saveAttempt(source, lessons[0], [0]);
    let partial = engine.transition(lessons[1], engine.createState(lessons[1]), {type:'NEXT'});
    engine.saveProgress(lessons[1], partial, () => source);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const old = {...target.values};
    const bundle = backup.capture(lessons, () => source).bundle;
    assert.equal(bundle.collectionId, 'stage-2');
    assert.ok(bundle.records.every(record => record.key.includes('.stage-2.')));
    const plan = backup.prepare(lessons, JSON.stringify(bundle), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    Object.keys(old).forEach(key => assert.equal(target.getItem(key), old[key]));
    assert.deepEqual(engine.loadProgress(lessons[1], () => target).state, partial);
    assert.equal(engine.score(lessons[0], engine.loadProgress(lessons[0], () => target).state), 4);
    assert.equal(tricky.load(lessons, () => target).queue.length, 1);
});
test('foreign backups are rejected in all three course directions', () => {
    const value = store();
    [elementary, junior, lessons].forEach(course => saveAttempt(value, course[0], [0]));
    [elementary, junior, lessons].forEach(from => {
        const encoded = JSON.stringify(backup.capture(from, () => value).bundle);
        [elementary, junior, lessons].filter(to => to !== from).forEach(to => {
            assert.throws(() => backup.prepare(to, encoded, () => value));
        });
    });
});
test('clearing Stage 2 review mistakes leaves original scores and earlier course records intact', () => {
    const value = store();
    saveAttempt(value, lessons[0], [0]);
    saveAttempt(value, elementary[0], [0]);
    saveAttempt(value, junior[0], [0]);
    const previous = Object.fromEntries(Object.entries(value.values).filter(([key]) => !key.includes('.stage-2.')));
    let state = tricky.transition(lessons, tricky.load(lessons, () => value).state, {type:'START'}, () => value);
    const ref = state.session.items[0];
    const item = tricky.view(lessons, state, () => value).items.find(item => item.key === ref.key);
    state = tricky.transition(lessons, state, {type:'ANSWER', value:item.word.id}, () => value);
    state = tricky.transition(lessons, state, {type:'NEXT'}, () => value);
    tricky.save('stage-2', state, () => value);
    assert.equal(tricky.load(lessons, () => value).queue.length, 0);
    assert.equal(engine.score(lessons[0], engine.loadProgress(lessons[0], () => value).state), 4);
    Object.keys(previous).forEach(key => assert.equal(value.getItem(key), previous[key]));
});
test('course expansion preserves old Set 1 scores, saved places, mixed and tricky sessions and backups', () => {
    const first = lessons.slice(0, 5), source = store(), target = store();
    saveAttempt(source, first[0], [0]);
    const partial = engine.transition(first[1], engine.createState(first[1]), {type:'NEXT'});
    engine.saveProgress(first[1], partial, () => source);
    let review = mixed.transition(first, mixed.load(set, first, () => source).state, {type:'START'}, () => 0.4);
    review = mixed.transition(first, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(first, review, {type:'NEXT'});
    mixed.save(set, review, () => source);
    let history = tricky.transition(first, tricky.load(first, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(first, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(first, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values);
    const oldBackup = backup.capture(first, () => source).bundle;
    assert.equal(engine.score(lessons[0], engine.loadProgress(lessons[0], () => source).state), 4);
    assert.deepEqual(engine.loadProgress(lessons[1], () => source).state, partial);
    assert.deepEqual(mixed.load(set, lessons.slice(0, 5), () => source).state, review);
    assert.deepEqual(tricky.load(lessons, () => source).state, history);
    assert.equal(engine.getCourseProgress(lessons, () => source).completed, 1);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const restore = backup.prepare(lessons, JSON.stringify(oldBackup), () => target);
    assert.equal(backup.restore(lessons, restore, () => target).ok, true);
    assert.deepEqual(engine.loadProgress(lessons[1], () => target).state, partial);
    assert.deepEqual(mixed.load(set, first, () => target).state, review);
    assert.deepEqual(tricky.load(lessons, () => target).state, history);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 3 preserves both earlier sets and restores a ten-lesson backup with a Set 2 review in progress', () => {
    const previous = lessons.slice(0, 10), members = previous.slice(5, 10);
    const group = {...raw.sets[1], collection_id:'stage-2'};
    const source = store(), target = store();
    saveAttempt(source, previous[0], [0]);
    saveAttempt(source, previous[9], [1]);
    const partial = engine.transition(previous[7], engine.createState(previous[7]), {type:'NEXT'});
    engine.saveProgress(previous[7], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    assert.equal(engine.score(lessons[9], engine.loadProgress(lessons[9], () => source).state), 4);
    assert.deepEqual(engine.loadProgress(lessons[7], () => source).state, partial);
    assert.deepEqual(mixed.load(group, members, () => source).state, review);
    assert.deepEqual(tricky.load(lessons, () => source).state, history);
    assert.equal(engine.getCourseProgress(lessons, () => source).completed, 2);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    assert.equal(engine.score(lessons[9], engine.loadProgress(lessons[9], () => target).state), 4);
    assert.deepEqual(engine.loadProgress(lessons[7], () => target).state, partial);
    assert.deepEqual(mixed.load(group, members, () => target).state, review);
    assert.deepEqual(tricky.load(lessons, () => target).state, history);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 4 preserves all three earlier sets and restores a fifteen-lesson backup with a Set 3 review in progress', () => {
    const previous = lessons.slice(0, 15), members = previous.slice(10, 15);
    const group = {...raw.sets[2], collection_id:'stage-2'};
    const source = store(), target = store();
    [0, 9, 14].forEach(index => saveAttempt(source, previous[index], [1]));
    const partial = engine.transition(previous[13], engine.createState(previous[13]), {type:'NEXT'});
    engine.saveProgress(previous[13], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    [0, 9, 14].forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => source).state), 4));
    assert.deepEqual(engine.loadProgress(lessons[13], () => source).state, partial);
    assert.deepEqual(mixed.load(group, members, () => source).state, review);
    assert.deepEqual(tricky.load(lessons, () => source).state, history);
    assert.equal(engine.getCourseProgress(lessons, () => source).completed, 3);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    [0, 9, 14].forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => target).state), 4));
    assert.deepEqual(engine.loadProgress(lessons[13], () => target).state, partial);
    assert.deepEqual(mixed.load(group, members, () => target).state, review);
    assert.deepEqual(tricky.load(lessons, () => target).state, history);
    assert.equal(engine.getCourseProgress(lessons, () => target).completed, 3);
    assert.equal(engine.getCourseProgress(lessons, () => target).total, lessons.length);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 5 restores a twenty-lesson backup with old scores, a saved question and a Set 4 review in progress', () => {
    const previous = lessons.slice(0, 20), members = previous.slice(15, 20);
    const group = {...raw.sets[3], collection_id:'stage-2'};
    const source = store(), target = store();
    [0, 9, 14, 19].forEach(index => saveAttempt(source, previous[index], [1]));
    let partial = engine.createState(previous[18]);
    for (let index = 0; index < 5; index++) partial = engine.transition(previous[18], partial, {type:'NEXT'});
    partial = engine.transition(previous[18], partial, {type:'ANSWER', value:previous[18].questions[0].word_id});
    partial = engine.transition(previous[18], partial, {type:'NEXT'});
    assert.equal(partial.stage, 'practice');
    assert.equal(partial.questionIndex, 1);
    engine.saveProgress(previous[18], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    function check(value) {
        [0, 9, 14, 19].forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => value).state), 4));
        assert.deepEqual(engine.loadProgress(lessons[18], () => value).state, partial);
        assert.deepEqual(mixed.load(group, members, () => value).state, review);
        assert.deepEqual(tricky.load(lessons, () => value).state, history);
        assert.equal(engine.getCourseProgress(lessons, () => value).completed, 4);
        assert.equal(engine.getCourseProgress(lessons, () => value).total, lessons.length);
    }
    check(source);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    check(target);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 6 restores a twenty-five-lesson backup including a saved theatre question and unfinished Set 5 review', () => {
    const previous = lessons.slice(0, 25), members = previous.slice(20, 25);
    const group = {...raw.sets[4], collection_id:'stage-2'};
    const source = store(), target = store();
    [0, 9, 14, 19, 24].forEach(index => saveAttempt(source, previous[index], [1]));
    let partial = engine.createState(previous[21]);
    for (let index = 0; index < 5; index++) partial = engine.transition(previous[21], partial, {type:'NEXT'});
    for (let index = 0; index < 3; index++) {
        partial = engine.transition(previous[21], partial, {type:'ANSWER', value:previous[21].questions[index].word_id});
        partial = engine.transition(previous[21], partial, {type:'NEXT'});
    }
    assert.equal(partial.stage, 'practice');
    assert.equal(previous[21].questions[partial.questionIndex].word_id, 218);
    engine.saveProgress(previous[21], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    function check(value) {
        [0, 9, 14, 19, 24].forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => value).state), 4));
        assert.deepEqual(engine.loadProgress(lessons[21], () => value).state, partial);
        assert.deepEqual(mixed.load(group, members, () => value).state, review);
        assert.deepEqual(tricky.load(lessons, () => value).state, history);
        assert.equal(engine.getCourseProgress(lessons, () => value).completed, 5);
        assert.equal(engine.getCourseProgress(lessons, () => value).total, lessons.length);
    }
    check(source);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    check(target);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 7 restores a thirty-lesson backup with earlier scores, a saved question and unfinished Set 6 review', () => {
    const previous = lessons.slice(0, 30), members = previous.slice(25, 30);
    const group = {...raw.sets[5], collection_id:'stage-2'};
    const source = store(), target = store();
    [0, 9, 14, 19, 24, 29].forEach(index => saveAttempt(source, previous[index], [1]));
    let partial = engine.createState(previous[28]);
    for (let index = 0; index < 5; index++) partial = engine.transition(previous[28], partial, {type:'NEXT'});
    for (let index = 0; index < 2; index++) {
        partial = engine.transition(previous[28], partial, {type:'ANSWER', value:previous[28].questions[index].word_id});
        partial = engine.transition(previous[28], partial, {type:'NEXT'});
    }
    assert.equal(partial.stage, 'practice');
    assert.equal(partial.questionIndex, 2);
    engine.saveProgress(previous[28], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    function check(value) {
        [0, 9, 14, 19, 24, 29].forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => value).state), 4));
        assert.deepEqual(engine.loadProgress(lessons[28], () => value).state, partial);
        assert.deepEqual(mixed.load(group, members, () => value).state, review);
        assert.deepEqual(tricky.load(lessons, () => value).state, history);
        assert.equal(engine.getCourseProgress(lessons, () => value).completed, 6);
        assert.equal(engine.getCourseProgress(lessons, () => value).total, lessons.length);
    }
    check(source);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    check(target);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 8 restores a thirty-five-lesson backup with old scores, a saved question and unfinished Set 7 review', () => {
    const previous = lessons.slice(0, 35), members = previous.slice(30, 35);
    const group = {...raw.sets[6], collection_id:'stage-2'};
    const source = store(), target = store();
    [0, 9, 14, 19, 24, 29, 34].forEach(index => saveAttempt(source, previous[index], [1]));
    let partial = engine.createState(previous[33]);
    for (let index = 0; index < 5; index++) partial = engine.transition(previous[33], partial, {type:'NEXT'});
    for (let index = 0; index < 2; index++) {
        partial = engine.transition(previous[33], partial, {type:'ANSWER', value:previous[33].questions[index].word_id});
        partial = engine.transition(previous[33], partial, {type:'NEXT'});
    }
    assert.equal(partial.stage, 'practice');
    assert.equal(partial.questionIndex, 2);
    engine.saveProgress(previous[33], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    function check(value) {
        [0, 9, 14, 19, 24, 29, 34].forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => value).state), 4));
        assert.deepEqual(engine.loadProgress(lessons[33], () => value).state, partial);
        assert.deepEqual(mixed.load(group, members, () => value).state, review);
        assert.deepEqual(tricky.load(lessons, () => value).state, history);
        assert.equal(engine.getCourseProgress(lessons, () => value).completed, 7);
        assert.equal(engine.getCourseProgress(lessons, () => value).total, lessons.length);
    }
    check(source);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    check(target);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 9 restores a forty-lesson backup with old scores, a saved guided-lesson question and unfinished Set 8 review', () => {
    const previous = lessons.slice(0, 40), members = previous.slice(35, 40);
    const group = {...raw.sets[7], collection_id:'stage-2'};
    const source = store(), target = store();
    [0, 9, 14, 19, 24, 29, 34, 39].forEach(index => saveAttempt(source, previous[index], [1]));
    let partial = engine.createState(previous[37]);
    for (let index = 0; index < 5; index++) partial = engine.transition(previous[37], partial, {type:'NEXT'});
    for (let index = 0; index < 2; index++) {
        partial = engine.transition(previous[37], partial, {type:'ANSWER', value:previous[37].questions[index].word_id});
        partial = engine.transition(previous[37], partial, {type:'NEXT'});
    }
    assert.equal(previous[37].practice_mode, 'guided_vocabulary');
    assert.equal(partial.stage, 'practice');
    assert.equal(partial.questionIndex, 2);
    engine.saveProgress(previous[37], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    function check(value) {
        [0, 9, 14, 19, 24, 29, 34, 39].forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => value).state), 4));
        assert.deepEqual(engine.loadProgress(lessons[37], () => value).state, partial);
        assert.deepEqual(mixed.load(group, members, () => value).state, review);
        assert.deepEqual(tricky.load(lessons, () => value).state, history);
        assert.equal(engine.getCourseProgress(lessons, () => value).completed, 8);
        assert.equal(engine.getCourseProgress(lessons, () => value).total, lessons.length);
    }
    check(source);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    check(target);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 10 restores a forty-five-lesson backup with earlier scores, a saved question and unfinished Set 9 review', () => {
    const previous = lessons.slice(0, 45), members = previous.slice(40, 45);
    const group = {...raw.sets[8], collection_id:'stage-2'};
    const source = store(), target = store();
    [0, 9, 14, 19, 24, 29, 34, 39, 44].forEach(index => saveAttempt(source, previous[index], [1]));
    let partial = engine.createState(previous[43]);
    for (let index = 0; index < 5; index++) partial = engine.transition(previous[43], partial, {type:'NEXT'});
    for (let index = 0; index < 2; index++) {
        partial = engine.transition(previous[43], partial, {type:'ANSWER', value:previous[43].questions[index].word_id});
        partial = engine.transition(previous[43], partial, {type:'NEXT'});
    }
    assert.equal(partial.stage, 'practice');
    assert.equal(partial.questionIndex, 2);
    engine.saveProgress(previous[43], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    function check(value) {
        [0, 9, 14, 19, 24, 29, 34, 39, 44].forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => value).state), 4));
        assert.deepEqual(engine.loadProgress(lessons[43], () => value).state, partial);
        assert.deepEqual(mixed.load(group, members, () => value).state, review);
        assert.deepEqual(tricky.load(lessons, () => value).state, history);
        assert.equal(engine.getCourseProgress(lessons, () => value).completed, 9);
        assert.equal(engine.getCourseProgress(lessons, () => value).total, lessons.length);
    }
    check(source);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    check(target);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 11 restores a fifty-lesson backup with earlier scores, a saved question and unfinished Set 10 review', () => {
    const previous = lessons.slice(0, 50), members = previous.slice(45, 50);
    const group = {...raw.sets[9], collection_id:'stage-2'};
    const source = store(), target = store();
    [0, 9, 14, 19, 24, 29, 34, 39, 44, 49].forEach(index => saveAttempt(source, previous[index], [1]));
    let partial = engine.createState(previous[48]);
    for (let index = 0; index < 5; index++) partial = engine.transition(previous[48], partial, {type:'NEXT'});
    for (let index = 0; index < 2; index++) {
        partial = engine.transition(previous[48], partial, {type:'ANSWER', value:previous[48].questions[index].word_id});
        partial = engine.transition(previous[48], partial, {type:'NEXT'});
    }
    assert.equal(partial.stage, 'practice');
    assert.equal(partial.questionIndex, 2);
    engine.saveProgress(previous[48], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    function check(value) {
        [0, 9, 14, 19, 24, 29, 34, 39, 44, 49].forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => value).state), 4));
        assert.deepEqual(engine.loadProgress(lessons[48], () => value).state, partial);
        assert.deepEqual(mixed.load(group, members, () => value).state, review);
        assert.deepEqual(tricky.load(lessons, () => value).state, history);
        assert.equal(engine.getCourseProgress(lessons, () => value).completed, 10);
        assert.equal(engine.getCourseProgress(lessons, () => value).total, lessons.length);
    }
    check(source);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    check(target);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 12 restores a fifty-five-lesson backup with old scores, a saved mountain range question and unfinished Set 11 review', () => {
    const previous = lessons.slice(0, 55), members = previous.slice(50, 55);
    const group = {...raw.sets[10], collection_id:'stage-2'};
    const source = store(), target = store();
    [0, 9, 14, 19, 24, 29, 34, 39, 44, 49, 54].forEach(index => saveAttempt(source, previous[index], [1]));
    let partial = engine.createState(previous[50]);
    for (let index = 0; index < 5; index++) partial = engine.transition(previous[50], partial, {type:'NEXT'});
    for (let index = 0; index < 3; index++) {
        partial = engine.transition(previous[50], partial, {type:'ANSWER', value:previous[50].questions[index].word_id});
        partial = engine.transition(previous[50], partial, {type:'NEXT'});
    }
    assert.equal(partial.stage, 'practice');
    assert.equal(previous[50].questions[partial.questionIndex].word_id, 139);
    assert.equal(previous[50].practice_mode, 'supported_context');
    engine.saveProgress(previous[50], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    function check(value) {
        [0, 9, 14, 19, 24, 29, 34, 39, 44, 49, 54].forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => value).state), 4));
        assert.deepEqual(engine.loadProgress(lessons[50], () => value).state, partial);
        assert.deepEqual(mixed.load(group, members, () => value).state, review);
        assert.deepEqual(tricky.load(lessons, () => value).state, history);
        assert.equal(engine.getCourseProgress(lessons, () => value).completed, 11);
        assert.equal(engine.getCourseProgress(lessons, () => value).total, lessons.length);
    }
    check(source);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    check(target);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 13 restores a sixty-lesson backup with old scores, a saved pollination question and unfinished Set 12 review', () => {
    const previous = lessons.slice(0, 60), members = previous.slice(55, 60);
    const group = {...raw.sets[11], collection_id:'stage-2'};
    const source = store(), target = store();
    const completed = [0, 9, 14, 19, 24, 29, 34, 39, 44, 49, 54, 59];
    completed.forEach(index => saveAttempt(source, previous[index], [1]));
    let partial = engine.createState(previous[56]);
    for (let index = 0; index < 5; index++) partial = engine.transition(previous[56], partial, {type:'NEXT'});
    for (let index = 0; index < 4; index++) {
        partial = engine.transition(previous[56], partial, {type:'ANSWER', value:previous[56].questions[index].word_id});
        partial = engine.transition(previous[56], partial, {type:'NEXT'});
    }
    assert.equal(partial.stage, 'practice');
    assert.equal(previous[56].questions[partial.questionIndex].word_id, 548);
    engine.saveProgress(previous[56], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    function check(value) {
        completed.forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => value).state), 4));
        assert.deepEqual(engine.loadProgress(lessons[56], () => value).state, partial);
        assert.deepEqual(mixed.load(group, members, () => value).state, review);
        assert.deepEqual(tricky.load(lessons, () => value).state, history);
        assert.equal(engine.getCourseProgress(lessons, () => value).completed, 12);
        assert.equal(engine.getCourseProgress(lessons, () => value).total, lessons.length);
    }
    check(source);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    check(target);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('adding Set 14 restores a sixty-five-lesson backup with old scores, a saved migration question and unfinished Set 13 review', () => {
    const previous = lessons.slice(0, 65), members = previous.slice(60, 65);
    const group = {...raw.sets[12], collection_id:'stage-2'};
    const source = store(), target = store();
    const completed = [0, 9, 14, 19, 24, 29, 34, 39, 44, 49, 54, 59, 64];
    completed.forEach(index => saveAttempt(source, previous[index], [1]));
    let partial = engine.createState(previous[62]);
    for (let index = 0; index < 5; index++) partial = engine.transition(previous[62], partial, {type:'NEXT'});
    for (let index = 0; index < 4; index++) {
        partial = engine.transition(previous[62], partial, {type:'ANSWER', value:previous[62].questions[index].word_id});
        partial = engine.transition(previous[62], partial, {type:'NEXT'});
    }
    assert.equal(partial.stage, 'practice');
    assert.equal(previous[62].questions[partial.questionIndex].word_id, 387);
    engine.saveProgress(previous[62], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    function check(value) {
        completed.forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => value).state), 4));
        assert.deepEqual(engine.loadProgress(lessons[62], () => value).state, partial);
        assert.deepEqual(mixed.load(group, members, () => value).state, review);
        assert.deepEqual(tricky.load(lessons, () => value).state, history);
        assert.equal(engine.getCourseProgress(lessons, () => value).completed, 13);
        assert.equal(engine.getCourseProgress(lessons, () => value).total, lessons.length);
    }
    check(source);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    check(target);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});
test('full course retains a seventy-lesson backup, all earlier set scores, saved question and unfinished reviews', () => {
    const previous = lessons.slice(0, 70), members = previous.slice(65, 70);
    const group = {...raw.sets[13], collection_id:'stage-2'};
    const source = store(), target = store();
    const completed = Array.from({length:14}, (_, index) => index * 5);
    completed.forEach(index => saveAttempt(source, previous[index], [1]));
    let partial = engine.createState(previous[68]);
    for (let index = 0; index < 5; index++) partial = engine.transition(previous[68], partial, {type:'NEXT'});
    for (let index = 0; index < 4; index++) {
        partial = engine.transition(previous[68], partial, {type:'ANSWER', value:previous[68].questions[index].word_id});
        partial = engine.transition(previous[68], partial, {type:'NEXT'});
    }
    assert.equal(partial.stage, 'practice');
    assert.equal(previous[68].questions[partial.questionIndex].word_id, 634);
    engine.saveProgress(previous[68], partial, () => source);
    let review = mixed.transition(members, mixed.load(group, members, () => source).state, {type:'START'}, () => 0.37);
    review = mixed.transition(members, review, {type:'ANSWER', value:review.session.items[0].wordId});
    review = mixed.transition(members, review, {type:'NEXT'});
    mixed.save(group, review, () => source);
    let history = tricky.transition(previous, tricky.load(previous, () => source).state, {type:'START'}, () => source);
    const item = tricky.view(previous, history, () => source).items.find(item => item.key === history.session.items[0].key);
    history = tricky.transition(previous, history, {type:'ANSWER', value:item.word.id}, () => source);
    tricky.save('stage-2', history, () => source);
    const before = JSON.stringify(source.values), file = backup.capture(previous, () => source).bundle;
    function check(value) {
        completed.forEach(index => assert.equal(engine.score(lessons[index], engine.loadProgress(lessons[index], () => value).state), 4));
        assert.deepEqual(engine.loadProgress(lessons[68], () => value).state, partial);
        assert.deepEqual(mixed.load(group, members, () => value).state, review);
        assert.deepEqual(tricky.load(lessons, () => value).state, history);
        assert.equal(engine.getCourseProgress(lessons, () => value).completed, 14);
        assert.equal(engine.getCourseProgress(lessons, () => value).total, 140);
        assert.equal(engine.loadProgress(lessons[70], () => value).state.stage, 'learn');
    }
    check(source);
    assert.equal(JSON.stringify(source.values), before);
    saveAttempt(target, elementary[0], [0]);
    saveAttempt(target, junior[0], [0, 1]);
    const earlier = {...target.values};
    const plan = backup.prepare(lessons, JSON.stringify(file), () => target);
    assert.equal(backup.restore(lessons, plan, () => target).ok, true);
    check(target);
    Object.keys(earlier).forEach(key => assert.equal(target.getItem(key), earlier[key]));
});

test('a complete 140-lesson backup restores the final set and all course scores', () => {
    const source = store(), target = store();
    lessons.forEach(lesson => saveAttempt(source, lesson, []));
    const bundle = backup.capture(lessons, () => source).bundle;
    const prepared = backup.prepare(lessons, JSON.stringify(bundle), () => target);
    assert.equal(backup.restore(lessons, prepared, () => target).ok, true);
    const progress = engine.getCourseProgress(lessons, () => target);
    assert.equal(progress.completed, 140);
    assert.equal(progress.total, 140);
    assert.equal(engine.score(lessons[139], engine.loadProgress(lessons[139], () => target).state), 5);
    assert.equal(tricky.load(lessons, () => target).queue.length, 0);
});
console.log(count + ' real Stage 2 state checks passed.');
