// Run with: node tests/learn/test_lesson_player.js
const assert = require('assert').strict;
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const engine = require('../../static/learn/lesson_state');
const course = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data/elementary_lessons.json'), 'utf8'));
const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data/elementary_words.json'), 'utf8'));
const source = fs.readFileSync(path.join(__dirname, '../../static/learn/lesson.js'), 'utf8');
const lessons = course.lessons.map(lesson => Object.assign({}, lesson, {
    collection_id: course.id,
    words: lesson.word_ids.map(id => Object.assign({}, catalog.words.find(word => word.id === id), {
        display_word: lesson.word_labels && lesson.word_labels[id] || catalog.words.find(word => word.id === id).word,
    })),
}));
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
function storage() { const values = {}; return {getItem: key => values[key] || null, setItem: (key, value) => { values[key] = value; }}; }
function element() {
    const classes = new Set();
    return {textContent: '', hidden: false, children: [], events: {}, attributes: {},
        get firstChild() { return this.children[0]; },
        appendChild(child) { this.children.push(child); },
        removeChild(child) { this.children.splice(this.children.indexOf(child), 1); },
        addEventListener(event, callback) { this.events[event] = callback; },
        setAttribute(name, value) { this.attributes[name] = value; },
        removeAttribute(name) { delete this.attributes[name]; }, focus() {},
        classList: {add: name => classes.add(name), toggle: (name, enabled) => enabled ? classes.add(name) : classes.delete(name)},
    };
}
function mount(lesson, store, reviewEngine) {
    const ids = {}, events = {};
    function get(id) { if (!ids[id]) ids[id] = element(); return ids[id]; }
    get('lesson-data').textContent = JSON.stringify(lesson);
    const steps = ['learn', 'practice', 'review', 'results'].map(stage => Object.assign(element(), {dataset: {stage}}));
    vm.runInNewContext(source, {document: {getElementById: get, createElement: () => element(),
        querySelectorAll: () => steps, querySelector: () => element()}, window: {WordierLessons: engine, WordierReview: reviewEngine, localStorage: store,
            addEventListener: (event, handler) => { events[event] = handler; }}});
    return {ids, events, click: id => get(id).events.click()};
}
function learn(ui) { for (let i = 0; i < 5; i++) ui.click('next-word'); }

test('all contextual lesson types render their choices and complete with stored results', () => {
    lessons.filter(lesson => lesson.practice_mode && lesson.practice_mode !== 'guided_vocabulary').forEach(lesson => {
        const store = storage(), ui = mount(lesson, store); learn(ui);
        lesson.questions.forEach(question => {
            assert.equal(ui.ids['question-heading'].textContent, question.prompt);
            const choice = ui.ids['answer-options'].children[question.option_ids.indexOf(question.word_id)];
            assert.equal(choice.textContent, question.option_labels && question.option_labels[question.word_id] ||
                lesson.words.find(word => word.id === question.word_id).display_word);
            choice.events.click(); ui.click('next-question');
        });
        assert.equal(ui.ids['results-stage'].hidden, false);
        assert.equal(engine.loadProgress(lesson, () => store).state.stage, 'results');
    });
});
test('full contractions render as phrases, restore an answered choice, and review the missed form', () => {
    const lesson = lessons[95], store = storage(); let ui = mount(lesson, store); learn(ui);
    lesson.questions.slice(0, 4).forEach(question => {
        ui.ids['answer-options'].children[question.option_ids.indexOf(question.word_id)].events.click();
        ui.click('next-question');
    });
    const question = lesson.questions[4];
    const wrong = question.option_ids.findIndex(id => id !== question.word_id);
    ui.ids['answer-options'].children[wrong].events.click();
    assert.equal(ui.ids['feedback-heading'].textContent, 'The answer is do not.');
    ui = mount(lesson, store);
    assert.equal(ui.ids['answer-options'].children.every(choice => choice.disabled), true);
    assert.equal(ui.ids['feedback-heading'].textContent, 'The answer is do not.');
    ui.click('next-question');
    assert.equal(ui.ids['word-heading'].textContent, "n't in don't / can't");
    ui.click('next-word');
    assert.equal(ui.ids['results-score'].textContent, '4 of 5 correct on your first try.');
});
test('taking a new contextual lesson leaves every existing saved lesson byte-for-byte intact', () => {
    const store = storage();
    lessons.slice(0, 40).forEach(lesson => engine.saveProgress(lesson, engine.createState(lesson), () => store));
    const saved = lessons.slice(0, 40).map(lesson => store.getItem(engine.storageKey(lesson)));
    const ui = mount(lessons[95], store); learn(ui);
    lessons.slice(0, 40).forEach((lesson, index) => assert.equal(store.getItem(engine.storageKey(lesson)), saved[index]));
});
test('the explicit lesson restart reopens a word missed again after a successful review', () => {
    const review = require('../../static/learn/review_state');
    const target = lessons[0], store = storage();
    let original = engine.createState(target);
    target.words.forEach(() => { original = engine.transition(target, original, {type: 'NEXT'}); });
    target.questions.forEach((question, index) => {
        original = engine.transition(target, original, {type: 'ANSWER', value: index === 0 ?
            question.option_ids.find(id => id !== question.word_id) : question.word_id});
        original = engine.transition(target, original, {type: 'NEXT'});
    });
    while (original.stage === 'review') original = engine.transition(target, original, {type: 'NEXT'});
    engine.saveProgress(target, original, () => store);
    let history = review.transition(lessons, review.load(lessons, () => store).state, {type: 'START'}, () => store);
    history = review.transition(lessons, history, {type: 'ANSWER', value: target.questions[0].word_id}, () => store);
    history = review.transition(lessons, history, {type: 'NEXT'}, () => store);
    review.save(target.collection_id, history, () => store);
    assert.equal(review.load(lessons, () => store).queue.length, 0);
    const ui = mount(target, store, review); ui.click('restart-request'); ui.click('restart-confirm');
    assert.equal(engine.loadProgress(target, () => store).state.stage, 'learn');
    engine.saveProgress(target, original, () => store);
    assert.equal(review.load(lessons, () => store).queue.length, 1);
});
test('a stale lesson answer cannot overwrite progress changed in another tab', () => {
    const target = lessons[0], store = storage(), ui = mount(target, store); learn(ui);
    const oldAnswer = ui.ids['answer-options'].children[0];
    const changed = engine.createState(target); engine.saveProgress(target, changed, () => store);
    const before = store.getItem(engine.storageKey(target)); oldAnswer.events.click();
    assert.equal(store.getItem(engine.storageKey(target)), before);
    assert.equal(ui.ids['word-stage'].hidden, false);
    assert.ok(ui.ids['lesson-storage-notice'].textContent.includes('changed in another tab'));
});
test('browser return and storage events restore the latest lesson position without writing', () => {
    const target = lessons[0], store = storage(), ui = mount(target, store);
    const changed = engine.transition(target, engine.createState(target), {type: 'NEXT'});
    engine.saveProgress(target, changed, () => store); const before = store.getItem(engine.storageKey(target));
    ui.events.storage(); assert.equal(ui.ids['word-heading'].textContent, target.words[1].word);
    ui.events.pageshow(); assert.equal(store.getItem(engine.storageKey(target)), before);
});
test('restart confirmation cannot erase a newer saved result', () => {
    const target = lessons[0], store = storage(), ui = mount(target, store); ui.click('restart-request');
    const changed = engine.transition(target, engine.createState(target), {type: 'NEXT'});
    engine.saveProgress(target, changed, () => store); const before = store.getItem(engine.storageKey(target));
    ui.click('restart-confirm'); assert.equal(store.getItem(engine.storageKey(target)), before);
    assert.equal(ui.ids['word-heading'].textContent, target.words[1].word);
});
test('an old answer callback cannot answer the following question', () => {
    const target = lessons[0], store = storage(), ui = mount(target, store); learn(ui);
    const old = ui.ids['answer-options'].children[0]; old.events.click(); ui.click('next-question'); old.events.click();
    assert.equal(engine.loadProgress(target, () => store).state.answers.length, 1);
    assert.equal(ui.ids['answer-feedback'].hidden, true);
});
test('a lesson can still reach its result in memory when storage writes fail', () => {
    const target = lessons[0], store = {getItem: () => null, setItem() { throw Error('Quota'); }};
    const ui = mount(target, store); learn(ui);
    target.questions.forEach(question => {
        ui.ids['answer-options'].children[question.option_ids.indexOf(question.word_id)].events.click();
        ui.click('next-question');
    });
    assert.equal(ui.ids['results-stage'].hidden, false);
    assert.equal(ui.ids['results-score'].textContent, '5 of 5 correct on your first try.');
    assert.equal(ui.ids['lesson-review-link'].hidden, true);
});
console.log(count + ' player checks passed.');
