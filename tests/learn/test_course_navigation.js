// Run with: node tests/learn/test_course_navigation.js
const assert = require('assert').strict;
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const course = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data/elementary_lessons.json'), 'utf8'));
const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data/elementary_words.json'), 'utf8'));
const source = fs.readFileSync(path.join(__dirname, '../../static/learn/course_navigation.js'), 'utf8');
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
function mount(hash = '') {
    const events = {};
    function control() {
        return {value: '', textContent: '', events: {}, addEventListener(event, callback) { this.events[event] = callback; }};
    }
    const search = control(), filter = control(), status = control();
    const groups = course.sets.map((set, index) => ({
        id: 'set-' + set.id, dataset: {setId: set.id}, open: index === 0, hidden: false,
        cards: course.lessons.filter(lesson => set.lesson_ids.includes(lesson.id)).map(lesson => ({
            id: lesson.id, hidden: false, dataset: {search: [course.lessons.indexOf(lesson) + 1, lesson.title, lesson.description]
                .concat(lesson.word_ids.map(id => { const word = catalog.words.find(word => word.id === id); return word.word + ' ' + word.meaning; })).join(' ')},
        })),
        querySelectorAll(selector) { assert.equal(selector, '[data-lesson-card]'); return this.cards; },
    }));
    const location = {hash};
    vm.runInNewContext(source, {
        document: {getElementById: id => ({'lesson-search': search, 'lesson-set-filter': filter, 'lesson-search-status': status})[id],
            querySelectorAll: selector => { assert.equal(selector, '[data-set-id]'); return groups; }},
        window: {location, addEventListener: (event, callback) => { events[event] = callback; },
            get localStorage() { throw new Error('Navigation must not access saved progress'); }},
    });
    return {search, filter, status, groups, location, events};
}

test('search finds a word case-insensitively and opens its set', () => {
    const ui = mount(); ui.search.value = '  CONTRACTIONS  '; ui.search.events.input();
    const group = ui.groups.find(group => group.dataset.setId === 'short-forms-and-conversation');
    assert.equal(group.hidden, false); assert.equal(group.open, true);
    assert.equal(group.cards.find(card => card.id === 'short-forms-and-contractions').hidden, false);
    assert.ok(ui.groups.filter(group => group.hidden).length > 0);
});
test('choosing a set shows its five lessons and search narrows that set', () => {
    const ui = mount(); ui.filter.value = course.sets[18].id; ui.filter.events.change();
    assert.equal(ui.groups.filter(group => !group.hidden).length, 1);
    assert.equal(ui.status.textContent, '5 lessons found.');
    ui.search.value = 'whom'; ui.search.events.input();
    assert.equal(ui.status.textContent, '1 lesson found.');
});
test('unmatched searches explain how to recover and clearing restores all lessons', () => {
    const ui = mount(); ui.search.value = 'zzzz-no-match'; ui.search.events.input();
    assert.equal(ui.groups.every(group => group.hidden), true);
    assert.ok(ui.status.textContent.includes('No lessons found'));
    ui.search.value = ''; ui.search.events.input();
    assert.equal(ui.status.textContent, '100 lessons found.');
    assert.equal(ui.groups.some(group => group.hidden), false);
});
test('a set URL opens a collapsed set and removes filters that would hide it', () => {
    const ui = mount(); ui.search.value = 'no-match'; ui.search.events.input();
    ui.filter.value = course.sets[0].id;
    ui.location.hash = '#set-' + course.sets[19].id; ui.events.hashchange();
    assert.equal(ui.search.value, ''); assert.equal(ui.filter.value, '');
    assert.equal(ui.groups[19].open, true); assert.equal(ui.groups[19].hidden, false);
});
test('an initial set URL opens the requested set and malformed hashes stay harmless', () => {
    assert.equal(mount('#set-' + course.sets[14].id).groups[14].open, true);
    assert.doesNotThrow(() => mount('#%invalid'));
});
test('search recognises the colour variant while retaining the legacy color word key', () => {
    const ui = mount(); ui.search.value = 'colour'; ui.search.events.input();
    const card = ui.groups[4].cards.find(card => card.id === 'making-art');
    assert.equal(card.hidden, false);
    assert.equal(catalog.words.find(word => word.id === 93).word, 'color');
});
test('lesson numbers find exactly one lesson, including the advertised lesson-number phrase', () => {
    ['96', 'lesson 96', 'Lesson96', '#96'].forEach(query => {
        const ui = mount(); ui.search.value = query; ui.search.events.input();
        assert.equal(ui.status.textContent, '1 lesson found.');
        assert.equal(ui.groups[19].cards.find(card => card.id === 'short-forms-and-contractions').hidden, false);
    });
    const ui = mount(); ui.search.value = '1'; ui.search.events.input();
    assert.equal(ui.groups[0].cards.filter(card => !card.hidden).length, 1);
    assert.equal(ui.groups[1].hidden, true);
});
test('the course-complete lesson-list link clears stale search filters', () => {
    const ui = mount(); ui.search.value = 'not-a-word'; ui.search.events.input();
    ui.location.hash = '#lesson-list'; ui.events.hashchange();
    assert.equal(ui.search.value, ''); assert.equal(ui.groups.some(group => group.hidden), false);
});
test('returning with a restored search field reapplies the filter to the cards', () => {
    const ui = mount(); ui.search.value = 'whom'; ui.events.pageshow();
    assert.equal(ui.status.textContent, '1 lesson found.');
});
test('returning with an older set hash keeps an active word search', () => {
    const ui = mount('#set-' + course.sets[0].id); ui.search.value = 'whom'; ui.events.pageshow();
    assert.equal(ui.search.value, 'whom'); assert.equal(ui.status.textContent, '1 lesson found.');
});
console.log(count + ' navigation checks passed.');
