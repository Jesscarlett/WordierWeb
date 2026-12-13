// Run with: node tests/learn/test_elementary.js (no npm dependencies required).
const assert = require('assert').strict;
const fs = require('fs');
const path = require('path');
const vm = require('vm');

function test(name, run) {
    run();
    console.log('PASS: ' + name);
}

const root = path.join(__dirname, '..', '..');
const words = JSON.parse(
    fs.readFileSync(path.join(__dirname, '../../dictionary/data', 'elementary_words.json'), 'utf8')
).words;
const source = fs.readFileSync(path.join(root, 'static', 'elementary_words.js'), 'utf8');

function openPage(initialIndex = 0) {
    const elements = {
        'elementary-words-data': {textContent: JSON.stringify(words)},
        fh_word: {textContent: words[initialIndex].word},
        fh_module: {textContent: 'Module ' + (Math.floor(initialIndex / 25) + 1) +
            ' - Word ' + words[initialIndex].id},
        fh_sentence: {textContent: '', hidden: true},
    };
    const context = vm.createContext({
        document: {
            getElementById: id => elements[id],
            querySelector: selector => {
                assert.equal(selector, '#fh_module strong');
                return elements.fh_module;
            },
        },
    });
    vm.runInContext(source, context);
    return {elements, context};
}

test('all 20 module buttons select the correct word and sentence', () => {
    const {elements, context} = openPage();
    for (let module = 1; module <= 20; module++) {
        context.show_module(String(module));
        const entry = words[(module - 1) * 25];
        assert.equal(elements.fh_word.textContent, entry.word);
        assert.equal(elements.fh_module.textContent, 'Module ' + module + ' - Word ' + entry.id);
        assert.equal(elements.fh_sentence.hidden, true);
        context.show_sentence();
        assert.equal(elements.fh_sentence.textContent, entry.sentence);
        assert.equal(elements.fh_sentence.hidden, false);
    }
});

test('forward navigation visits every word and wraps to the beginning', () => {
    const {elements, context} = openPage();
    for (let index = 1; index <= words.length; index++) {
        context.next_word();
        const entry = words[index % words.length];
        assert.equal(elements.fh_word.textContent, entry.word);
        assert.equal(elements.fh_module.textContent,
            'Module ' + (Math.floor((entry.id - 1) / 25) + 1) + ' - Word ' + entry.id);
        context.show_sentence();
        assert.equal(elements.fh_sentence.textContent, entry.sentence);
    }
});

test('backward navigation visits every word and wraps from the beginning', () => {
    const {elements, context} = openPage();
    for (let offset = 1; offset <= words.length; offset++) {
        context.last_word();
        const entry = words[(words.length - offset) % words.length];
        assert.equal(elements.fh_word.textContent, entry.word);
        assert.equal(elements.fh_module.textContent,
            'Module ' + (Math.floor((entry.id - 1) / 25) + 1) + ' - Word ' + entry.id);
    }
});

test('navigation continues from the randomly selected server word', () => {
    const {elements, context} = openPage(475);
    context.show_sentence();
    assert.equal(elements.fh_sentence.textContent, words[475].sentence);
    context.next_word();
    assert.equal(elements.fh_word.textContent, words[476].word);
    context.last_word();
    assert.equal(elements.fh_word.textContent, words[475].word);
});

test('changing words or modules clears the previous sentence', () => {
    for (const navigate of ['next_word()', 'last_word()', 'show_module("20")']) {
        const {elements, context} = openPage();
        context.show_sentence();
        vm.runInContext(navigate, context);
        assert.equal(elements.fh_sentence.hidden, true);
        assert.equal(elements.fh_sentence.textContent, '');
    }
});

test('invalid module selections leave the current word intact', () => {
    const {elements, context} = openPage(100);
    for (const module of ['0', '21', '-1', '1.5', 'invalid']) {
        context.show_module(module);
        assert.equal(elements.fh_word.textContent, words[100].word);
    }
});
