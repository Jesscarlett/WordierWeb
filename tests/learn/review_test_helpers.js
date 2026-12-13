const fs = require('fs');
const path = require('path');
const engine = require('../../static/learn/lesson_state');
const course = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data/elementary_lessons.json'), 'utf8'));
const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dictionary/data/elementary_words.json'), 'utf8'));
const lessons = course.lessons.map((lesson, index) => Object.assign({}, lesson, {
    collection_id: course.id, number: index + 1,
    set_id: course.sets.find(group => group.lesson_ids.includes(lesson.id)).id,
    url: '/learn/elementary/lessons/' + lesson.id + '/',
    words: lesson.word_ids.map(id => Object.assign({}, catalog.words.find(word => word.id === id), {
        display_word: lesson.word_labels && lesson.word_labels[id] || catalog.words.find(word => word.id === id).word,
    })),
}));
function storage() {
    const values = {};
    return {values, getItem: key => Object.prototype.hasOwnProperty.call(values, key) ? values[key] : null,
        setItem: (key, value) => { values[key] = value; }};
}
function attempt(lesson, wrongIndexes = []) {
    let state = engine.createState(lesson);
    lesson.words.forEach(() => { state = engine.transition(lesson, state, {type: 'NEXT'}); });
    lesson.questions.forEach((question, index) => {
        state = engine.transition(lesson, state, {type: 'ANSWER', value: wrongIndexes.includes(index) ?
            question.option_ids.find(id => id !== question.word_id) : question.word_id});
        state = engine.transition(lesson, state, {type: 'NEXT'});
    });
    while (state.stage === 'review') state = engine.transition(lesson, state, {type: 'NEXT'});
    return state;
}
function saveAttempt(store, lesson, wrongIndexes = []) { engine.saveProgress(lesson, attempt(lesson, wrongIndexes), () => store); }
module.exports = {lessons, storage, attempt, saveAttempt, engine};
