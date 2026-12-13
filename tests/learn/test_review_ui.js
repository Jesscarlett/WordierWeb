// Run with: node tests/learn/test_review_ui.js
const assert = require('assert').strict;
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const review = require('../../static/learn/review_state');
const {lessons, storage, saveAttempt, engine} = require('./review_test_helpers');
const source = fs.readFileSync(path.join(__dirname, '../../static/learn/review.js'), 'utf8');
const dashboard = fs.readFileSync(path.join(__dirname, '../../static/learn/review_dashboard.js'), 'utf8');
const mixed = require('../../static/learn/set_review_state');
const mixedSource = fs.readFileSync(path.join(__dirname, '../../static/learn/set_review.js'), 'utf8');
const mixedDashboard = fs.readFileSync(path.join(__dirname, '../../static/learn/set_review_dashboard.js'), 'utf8');
const groups = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data/elementary_lessons.json'), 'utf8')).sets;
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
function element() {
    const classes = new Set();
    return {textContent: '', hidden: false, children: [], events: {}, attributes: {},
        get firstChild() { return this.children[0]; },
        appendChild(child) { this.children.push(child); }, removeChild(child) { this.children.splice(this.children.indexOf(child), 1); },
        addEventListener(name, handler) { this.events[name] = handler; }, setAttribute(name, value) { this.attributes[name] = value; }, focus() {},
        classList: {add: name => classes.add(name), toggle: (name, on) => on ? classes.add(name) : classes.delete(name)},
    };
}
function mount(store, script = source, setIndex = 0) {
    const ids = {}, events = {}, footer = element();
    function get(id) { if (!ids[id]) ids[id] = element(); return ids[id]; }
    get('review-lessons-data').textContent = JSON.stringify(lessons);
    get('course-lessons-data').textContent = JSON.stringify(lessons);
    const set = Object.assign({collection_id: 'elementary'}, groups[setIndex]);
    const members = lessons.filter(lesson => set.lesson_ids.includes(lesson.id));
    get('set-review-data').textContent = JSON.stringify(set);
    get('set-review-lessons-data').textContent = JSON.stringify(members);
    const groupNodes = groups.map(group => ({dataset: {setId: group.id}, status: element(), link: element(),
        querySelector(selector) { return selector === '[data-set-review-status]' ? this.status : this.link; }}));
    const dashboardLessons = lessons.map(lesson => Object.assign({}, lesson, {set_id: groups.find(group => group.lesson_ids.includes(lesson.id)).id}));
    get('course-lessons-data').textContent = JSON.stringify(dashboardLessons);
    vm.runInNewContext(script, {document: {getElementById: get, createElement: element, querySelector: () => footer,
        querySelectorAll: selector => { assert.equal(selector, '[data-set-id]'); return groupNodes; }},
        window: {WordierReview: review, WordierSetReview: mixed, WordierReviewQuestion: require('../../static/learn/review_question'), localStorage: store, addEventListener: (name, handler) => { events[name] = handler; }}});
    return {ids, events, footer, members, set, groupNodes, click: id => get(id).events.click()};
}
function answer(ui, store, correct = true) {
    const view = review.load(lessons, () => store), session = view.state.session;
    const item = view.items.find(item => item.key === session.items[session.position].key);
    const id = correct ? item.question.word_id : item.question.option_ids.find(id => id !== item.question.word_id);
    ui.ids['review-options'].children[item.question.option_ids.indexOf(id)].events.click();
}
test('new learners see an empty list and a course link instead of an empty session', () => {
    const ui = mount(storage());
    assert.equal(ui.ids['review-player'].hidden, false); assert.equal(ui.ids['review-start'].hidden, true);
    assert.ok(ui.ids['review-empty-copy'].textContent.includes('missed answer'));
});
test('a full-contraction question renders phrases, restores feedback, and clears the word', () => {
    const store = storage(); saveAttempt(store, lessons[95], [4]);
    const original = store.getItem(engine.storageKey(lessons[95]));
    let ui = mount(store); ui.click('review-start');
    assert.equal(ui.ids['review-position'].textContent, 'Question 1 of 1');
    assert.ok(ui.ids['review-options'].children.some(button => button.textContent === 'do not'));
    assert.equal(ui.ids['review-options'].children.some(button => button.textContent === "n't"), false);
    answer(ui, store); ui = mount(store);
    assert.equal(ui.ids['review-options'].children.every(button => button.disabled), true);
    assert.equal(ui.ids['review-feedback'].hidden, false);
    ui.click('review-next');
    assert.equal(ui.ids['review-score'].textContent, '1 of 1 correct in this review.');
    assert.equal(ui.ids['review-another'].hidden, true);
    assert.equal(store.getItem(engine.storageKey(lessons[95])), original);
});
test('supported reading is shown for the original question and missed reviews remain due', () => {
    const store = storage(); saveAttempt(store, lessons[71], [0]); const ui = mount(store); ui.click('review-start');
    assert.equal(ui.ids['review-reading'].hidden, false);
    assert.equal(ui.ids['review-reading-copy'].textContent, lessons[71].reading.text);
    answer(ui, store, false); ui.click('review-next');
    assert.equal(ui.ids['review-score'].textContent, '0 of 1 correct in this review.');
    assert.equal(ui.ids['review-another'].hidden, false); assert.equal(review.load(lessons, () => store).queue.length, 1);
});
test('old answer callbacks cannot answer the next question or overwrite a changed tab', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0, 1]); const ui = mount(store); ui.click('review-start');
    const old = ui.ids['review-options'].children[0]; answer(ui, store); ui.click('review-next');
    old.events.click();
    assert.equal(review.load(lessons, () => store).state.session.answers.length, 1);
    assert.equal(ui.ids['review-feedback'].hidden, true);
    saveAttempt(store, lessons[0], []); ui.events.storage();
    assert.equal(ui.ids['review-intro'].hidden, false); assert.equal(ui.ids['review-start'].hidden, true);
});
test('readable lessons can still be reviewed in memory when writes fail', () => {
    const backing = storage(); saveAttempt(backing, lessons[95], [4]);
    const store = {getItem: backing.getItem, setItem() { throw new Error('Quota'); }};
    const ui = mount(store); ui.click('review-start');
    assert.ok(ui.ids['review-notice'].textContent.includes('cannot be saved'));
    const question = lessons[95].questions[4];
    ui.ids['review-options'].children[question.option_ids.indexOf(question.word_id)].events.click(); ui.click('review-next');
    assert.equal(ui.ids['review-score'].textContent, '1 of 1 correct in this review.');
    assert.equal(ui.ids['review-results'].hidden, false);
});
test('unavailable storage explains why the saved review list cannot be read', () => {
    const ui = mount({getItem() { throw new Error('Blocked'); }});
    assert.ok(ui.ids['review-intro-heading'].textContent.includes('unavailable'));
    assert.equal(ui.ids['review-notice'].hidden, false);
});
test('the dashboard updates the count and resume action after review storage changes', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0, 1]); const ui = mount(store, dashboard);
    assert.ok(ui.ids['course-review-copy'].textContent.includes('2 words'));
    const state = review.transition(lessons, review.load(lessons, () => store).state, {type: 'START'}, () => store);
    review.save('elementary', state, () => store); ui.events.storage();
    assert.equal(ui.ids['course-review-link'].textContent, 'Continue review');
});
test('mixed review renders full forms and restores answered feedback before completing', () => {
    const store = storage(); let ui = mount(store, mixedSource, 19); ui.click('review-start');
    const state = mixed.load(ui.set, ui.members, () => store).state;
    const item = mixed.findItem(ui.members, state.session.items[0]);
    ui.ids['review-options'].children[item.question.option_ids.indexOf(item.question.word_id)].events.click();
    ui = mount(store, mixedSource, 19);
    assert.equal(ui.ids['review-options'].children.every(button => button.disabled), true);
    assert.equal(ui.ids['review-feedback'].hidden, false);
    ui.click('review-next');
    let fullFormSeen = false;
    for (let round = 0; round < 3; round++) {
        let latest = mixed.load(ui.set, ui.members, () => store).state;
        while (!latest.session.done) {
            const current = mixed.findItem(ui.members, latest.session.items[latest.session.position]);
            if (current.word.id === 292) {
                assert.ok(ui.ids['review-options'].children.some(button => button.textContent === 'do not'));
                fullFormSeen = true;
            }
            ui.ids['review-options'].children[current.question.option_ids.indexOf(current.question.word_id)].events.click();
            ui.click('review-next'); latest = mixed.load(ui.set, ui.members, () => store).state;
        }
        assert.equal(ui.ids['review-score'].textContent, '10 of 10 correct in this mixed review.');
        if (round < 2) ui.click('review-another');
    }
    assert.equal(fullFormSeen, true);
});
test('mixed review keeps reading context and links missed words back to their lesson', () => {
    const store = storage(), ui = mount(store, mixedSource, 14); ui.click('review-start'); let wrong = false;
    let state = mixed.load(ui.set, ui.members, () => store).state;
    while (!state.session.done) {
        const item = mixed.findItem(ui.members, state.session.items[state.session.position]);
        let id = item.question.word_id;
        if (item.lesson.reading) {
            assert.equal(ui.ids['review-reading'].hidden, false);
            assert.equal(ui.ids['review-reading-copy'].textContent, item.lesson.reading.text);
            if (!wrong) { id = item.question.option_ids.find(id => id !== item.question.word_id); wrong = true; }
        }
        ui.ids['review-options'].children[item.question.option_ids.indexOf(id)].events.click(); ui.click('review-next');
        state = mixed.load(ui.set, ui.members, () => store).state;
    }
    assert.equal(ui.ids['review-score'].textContent, '9 of 10 correct in this mixed review.');
    assert.equal(ui.ids['set-review-missed'].children.length, 1);
    assert.equal(ui.ids['set-review-tricky-link'].hidden, false);
    assert.ok(ui.ids['set-review-missed'].children[0].children[0].href.startsWith('/learn/elementary/lessons/'));
});
test('a stale mixed-review answer cannot answer the next question', () => {
    const store = storage(), ui = mount(store, mixedSource); ui.click('review-start');
    const state = mixed.load(ui.set, ui.members, () => store).state;
    const item = mixed.findItem(ui.members, state.session.items[0]);
    const old = ui.ids['review-options'].children[item.question.option_ids.indexOf(item.question.word_id)];
    old.events.click(); ui.click('review-next'); old.events.click();
    assert.equal(mixed.load(ui.set, ui.members, () => store).state.session.answers.length, 1);
    assert.equal(ui.ids['review-feedback'].hidden, true);
});
test('mixed review remains usable without storage and shows the save limitation', () => {
    const ui = mount({getItem() { throw Error('Blocked'); }, setItem() { throw Error('Blocked'); }}, mixedSource);
    ui.click('review-start');
    assert.equal(ui.ids['review-question-stage'].hidden, false);
    assert.ok(ui.ids['review-notice'].textContent.includes('cannot be saved'));
});
test('set review badges refresh saved scores independently from lesson progress', () => {
    const store = storage(), ui = mount(store, mixedDashboard);
    const set = {id: groups[0].id, collection_id: 'elementary'}, members = lessons.slice(0, 5);
    let state = mixed.transition(members, mixed.load(set, members, () => store).state, {type: 'START'});
    mixed.save(set, state, () => store); ui.events.storage();
    assert.equal(ui.groupNodes[0].link.textContent, 'Continue mixed review');
    while (!state.session.done) {
        const ref = state.session.items[state.session.position];
        state = mixed.transition(members, state, {type: 'ANSWER', value: ref.wordId});
        state = mixed.transition(members, state, {type: 'NEXT'});
    }
    mixed.save(set, state, () => store); ui.events.pageshow();
    assert.equal(ui.groupNodes[0].status.textContent, 'Last mixed review: 10/10 · Best: 10/10.');
    assert.equal(ui.groupNodes[1].link.textContent, 'Start mixed review');
});
test('a mixed-review miss flows through the tricky-word page without changing its score', () => {
    const store = storage(), ui = mount(store, mixedSource); ui.click('review-start');
    let state = mixed.load(ui.set, ui.members, () => store).state;
    while (!state.session.done) {
        const item = mixed.findItem(ui.members, state.session.items[state.session.position]);
        const id = state.session.position === 0 ? item.question.option_ids.find(id => id !== item.word.id) : item.word.id;
        ui.ids['review-options'].children[item.question.option_ids.indexOf(id)].events.click(); ui.click('review-next');
        state = mixed.load(ui.set, ui.members, () => store).state;
    }
    const original = store.getItem(mixed.storageKey(ui.set));
    const trickyUI = mount(store); trickyUI.click('review-start'); answer(trickyUI, store); trickyUI.click('review-next');
    assert.equal(review.load(lessons, () => store).queue.length, 0);
    assert.equal(store.getItem(mixed.storageKey(ui.set)), original);
    assert.equal(ui.ids['review-score'].textContent, '9 of 10 correct in this mixed review.');
});
test('returning to tricky words shows the current list instead of an old completed-session score', () => {
    const store = storage(); saveAttempt(store, lessons[0], [0]);
    const ui = mount(store); ui.click('review-start'); answer(ui, store); ui.click('review-next');
    assert.equal(ui.ids['review-results'].hidden, false);
    const savedHistory = store.getItem(review.storageKey('elementary'));
    const returning = mount(store);
    assert.equal(returning.ids['review-intro'].hidden, false);
    assert.equal(returning.ids['review-results'].hidden, true);
    assert.ok(returning.ids['review-intro-heading'].textContent.includes('caught up'));
    assert.equal(store.getItem(review.storageKey('elementary')), savedHistory);
});
console.log(count + ' review UI checks passed.');
