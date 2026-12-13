// Run with: node tests/learn/test_progress_backup_ui.js
const assert = require('assert').strict;
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const backup = require('../../static/learn/progress_backup_state');
const {lessons, storage, saveAttempt, engine} = require('./review_test_helpers');
const source = fs.readFileSync(path.join(__dirname, '../../static/learn/progress_backup.js'), 'utf8');
function store() { const value = storage(); value.removeItem = key => { delete value.values[key]; }; return value; }
function file(value) { return JSON.stringify(backup.capture(lessons, () => value).bundle); }
function mount(value, courseLessons = lessons) {
    const ids = {}, readers = [], downloads = [], blobs = [], events = {};
    function get(id) {
        if (!ids[id]) ids[id] = {textContent: '', hidden: false, disabled: false, checked: false, value: '', files: [], events: {},
            focus() {}, addEventListener(event, handler) { this.events[event] = handler; }};
        return ids[id];
    }
    get('progress-lessons-data').textContent = JSON.stringify(courseLessons);
    get('progress-preview').hidden = true; get('progress-restore').disabled = true;
    class Reader {
        constructor() { readers.push(this); }
        readAsText(selected) { this.file = selected; }
    }
    class BlobMock { constructor(parts, options) { this.parts = parts; this.type = options.type; } }
    vm.runInNewContext(source, {
        document: {getElementById: get, createElement: () => ({click() { downloads.push({href: this.href, download: this.download}); }}),
            body: {appendChild() {}, removeChild() {}}},
        window: {WordierProgressBackup: backup, localStorage: value,
            URL: {createObjectURL: blob => { blobs.push(blob); return 'blob:backup'; }, revokeObjectURL() {}},
            setTimeout: callback => callback(), addEventListener: (name, handler) => { events[name] = handler; }},
        FileReader: Reader, Blob: BlobMock,
    });
    function choose(encoded, complete = true) {
        get('progress-file').files = [{size: encoded.length}]; get('progress-file').events.change();
        const reader = readers[readers.length - 1];
        if (reader) { reader.result = encoded; if (complete) reader.onload(); }
        return reader;
    }
    function confirm() { get('progress-confirm').checked = true; get('progress-confirm').events.change(); }
    return {ids, choose, confirm, downloads, blobs, events, click: id => get(id).events.click()};
}
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }
test('an empty browser cannot download an empty progress backup', () => {
    const target = store(), ui = mount(target);
    assert.equal(ui.ids['progress-download'].disabled, true); assert.equal(ui.ids['progress-restore'].disabled, true);
    assert.deepEqual(target.values, {});
});
test('download creates a JSON file containing only Learn progress and never changes storage', () => {
    const target = store(); saveAttempt(target, lessons[0]); target.setItem('unrelated-token', 'private');
    const before = JSON.stringify(target.values), ui = mount(target); ui.click('progress-download');
    assert.equal(ui.downloads.length, 1); assert.ok(ui.downloads[0].download.startsWith('wordier-elementary-progress-'));
    const exported = JSON.parse(ui.blobs[0].parts[0]);
    assert.equal(exported.format, 'wordier-learn-progress'); assert.equal(exported.records.some(record => record.key === 'unrelated-token'), false);
    assert.equal(JSON.stringify(target.values), before);
});
test('another course downloads its own file and leaves Elementary progress untouched', () => {
    const junior = lessons.slice(0, 5).map(lesson => ({...lesson, collection_id: 'junior'}));
    const target = store(); saveAttempt(target, lessons[0], [0]); saveAttempt(target, junior[0], [1]);
    const before = JSON.stringify(target.values), ui = mount(target, junior); ui.click('progress-download');
    assert.ok(ui.downloads[0].download.startsWith('wordier-junior-progress-'));
    const exported = JSON.parse(ui.blobs[0].parts[0]);
    assert.equal(exported.collectionId, 'junior');
    assert.ok(exported.records.every(record => !record.key.includes('.elementary.')));
    assert.equal(JSON.stringify(target.values), before);
});
test('file selection previews progress and requires explicit confirmation before restoring', () => {
    const original = store(), target = store(); saveAttempt(original, lessons[0]); saveAttempt(target, lessons[1], [0]);
    const before = JSON.stringify(target.values), ui = mount(target); ui.choose(file(original));
    assert.equal(ui.ids['progress-preview'].hidden, false); assert.equal(ui.ids['progress-restore'].disabled, true);
    assert.equal(JSON.stringify(target.values), before); ui.click('progress-restore'); assert.equal(JSON.stringify(target.values), before);
    ui.confirm(); assert.equal(ui.ids['progress-restore'].disabled, false); ui.click('progress-restore');
    assert.equal(engine.loadProgress(lessons[0], () => target).state.stage, 'results');
    assert.equal(engine.loadProgress(lessons[1], () => target).found, false);
    assert.ok(ui.ids['progress-message'].textContent.includes('has been restored'));
    assert.equal(ui.ids['progress-preview'].hidden, true);
});
test('cancelling a preview leaves current progress unchanged', () => {
    const original = store(), target = store(); saveAttempt(original, lessons[0]); saveAttempt(target, lessons[1]);
    const before = JSON.stringify(target.values), ui = mount(target); ui.choose(file(original)); ui.confirm(); ui.click('progress-cancel');
    assert.equal(ui.ids['progress-preview'].hidden, true); assert.equal(ui.ids['progress-restore'].disabled, true);
    ui.click('progress-restore'); assert.equal(JSON.stringify(target.values), before);
});
test('invalid backup files show an error and cannot change saved progress', () => {
    const target = store(); saveAttempt(target, lessons[0]); const before = JSON.stringify(target.values), ui = mount(target);
    ui.choose('{bad'); assert.equal(ui.ids['progress-preview'].hidden, true);
    assert.ok(ui.ids['progress-message'].textContent.includes('not a valid progress backup'));
    assert.equal(JSON.stringify(target.values), before);
});
test('a slow earlier file read cannot replace a newer backup preview', () => {
    const a = store(), b = store(), target = store(); saveAttempt(a, lessons[0]); saveAttempt(b, lessons[1]);
    const ui = mount(target), earlier = ui.choose(file(a), false); ui.choose(file(b)); earlier.onload();
    ui.confirm(); ui.click('progress-restore');
    assert.equal(engine.loadProgress(lessons[1], () => target).found, true);
    assert.equal(engine.loadProgress(lessons[0], () => target).found, false);
});
test('progress changed in another tab after preview blocks restoration and asks for a new preview', () => {
    const original = store(), target = store(); saveAttempt(original, lessons[0]); const ui = mount(target); ui.choose(file(original)); ui.confirm();
    saveAttempt(target, lessons[1]); const before = JSON.stringify(target.values); ui.events.storage(); ui.click('progress-restore');
    assert.equal(JSON.stringify(target.values), before); assert.ok(ui.ids['progress-message'].textContent.includes('changed while this preview was open'));
    assert.equal(ui.ids['progress-restore'].disabled, true);
});
test('blocked storage disables download and cannot proceed to a restore preview', () => {
    const original = store(); saveAttempt(original, lessons[0]);
    const ui = mount({getItem() { throw Error('Blocked'); }});
    assert.equal(ui.ids['progress-download'].disabled, true); ui.choose(file(original));
    assert.equal(ui.ids['progress-preview'].hidden, true); assert.ok(ui.ids['progress-message'].textContent.includes('cannot be read'));
});
console.log(count + ' progress backup UI checks passed.');
