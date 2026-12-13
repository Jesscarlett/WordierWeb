// Run with: node tests/learn/test_lesson_scramble.js
const assert = require('assert').strict;
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const template = fs.readFileSync(path.join(__dirname, '../../dictionary/templates', 'fivehundredgame.html'), 'utf8');
const source = template.match(/<script>([\s\S]*?)<\/script>/)[1];
const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data', 'elementary_words.json'), 'utf8'));
const course = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data', 'elementary_lessons.json'), 'utf8'));
let count = 0;
function test(name, run) { run(); count++; console.log('PASS: ' + name); }

function game(word) {
    const ids = {};
    ['congrats', 'try-again', 'result-message', 'fh_keysentence', 'fh_answer',
        'fh_result_card', 'fh_word_cell', 'answer'].forEach(id => {
        const strong = {textContent: ''};
        ids[id] = {textContent: '', hidden: true, querySelector: selector => {
            assert.equal(selector, 'strong'); return strong;
        }};
    });
    ids.answer.textContent = word;
    ids.fh_word_cell.textContent = '__ '.repeat(word.length);
    ids.fh_keysentence.textContent = 'An example sentence.';
    const progress = {savedLesson: '{"stage":"results","answers":[68,77,198,242,398]}'};
    const original = JSON.stringify(progress);
    const forbiddenStorage = {
        getItem() { throw new Error('Scramble must not read lesson progress'); },
        setItem() { throw new Error('Scramble must not overwrite lesson progress'); },
        removeItem() { throw new Error('Scramble must not clear lesson progress'); },
    };
    const context = vm.createContext({
        document: {getElementById: id => ids[id]},
        localStorage: forbiddenStorage,
        window: {localStorage: forbiddenStorage},
    });
    vm.runInContext(source, context);
    return {ids, context, verifyProgress: () => assert.equal(JSON.stringify(progress), original)};
}

test('the existing letter controls solve every one of the 385 words in lessons offering a scramble', () => {
    const wordIds = course.lessons.filter(lesson => !lesson.practice_mode || lesson.practice_mode === 'guided_vocabulary').reduce((all, lesson) => all.concat(lesson.word_ids), []);
    assert.equal(wordIds.length, 385);
    wordIds.forEach(id => {
        const word = catalog.words.find(entry => entry.id === id).word;
        const {ids, context, verifyProgress} = game(word);
        word.split('').forEach(letter => context.compare_letter(letter.toUpperCase()));
        context.compare_word();
        assert.equal(ids.congrats.hidden, false, word);
        assert.equal(ids['try-again'].hidden, true, word);
        verifyProgress();
    });
});
test('incorrect or incomplete answers reset the letters and invite another try', () => {
    const {ids, context} = game('build');
    context.compare_letter('X');
    context.compare_word();
    assert.equal(ids['try-again'].hidden, false);
    assert.equal(ids.congrats.hidden, true);
    assert.equal(ids.fh_word_cell.textContent, '__ '.repeat(5));
    context.compare_letter('B');
    assert.equal(ids['try-again'].hidden, true);
});
test('revealing and clearing an answer preserve the independent lesson result', () => {
    const {ids, context, verifyProgress} = game('share');
    context.answer_word();
    assert.equal(ids.fh_answer.textContent, 'share');
    assert.equal(ids.fh_answer.hidden, false);
    assert.equal(ids.fh_result_card.hidden, false);
    context.clear_word();
    assert.equal(ids.fh_answer.hidden, true);
    assert.equal(ids.fh_result_card.hidden, true);
    assert.equal(ids.fh_word_cell.textContent, '__ '.repeat(5));
    verifyProgress();
});
test('repeated letters and extra clicks cannot overfill the answer', () => {
    const {ids, context} = game('book');
    'BOOK'.split('').forEach(letter => context.compare_letter(letter));
    const filled = ids.fh_word_cell.textContent;
    context.compare_letter('X');
    assert.equal(ids.fh_word_cell.textContent, filled);
    context.compare_word();
    assert.equal(ids.congrats.hidden, false);
});
test('standalone words with capitals continue to accept the same letter controls', () => {
    const {ids, context} = game('Mrs');
    'MRS'.split('').forEach(letter => context.compare_letter(letter));
    context.compare_word();
    assert.equal(ids.congrats.hidden, false);
});
console.log(count + ' scramble checks passed.');
