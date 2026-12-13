(function () {
    'use strict';
    var lesson = JSON.parse(document.getElementById('lesson-data').textContent);
    var engine = window.WordierLessons;
    var getStorage = function () { return window.localStorage; };
    var saved = engine.loadProgress(lesson, getStorage);
    var state = saved.state;
    var memoryOnly = false, restartStamp;
    var words = {};
    lesson.words.forEach(function (word) { words[word.id] = word; });

    function element(id) { return document.getElementById(id); }
    function stamp(value) { return JSON.stringify(value); }
    function wordLabel(word) { return word.display_word || word.word; }
    function optionLabel(question, wordId) {
        return question.option_labels && question.option_labels[String(wordId)] || wordLabel(words[wordId]);
    }
    function text(id, value) { element(id).textContent = value; }
    function storageNotice(message) {
        text('lesson-storage-notice', message);
        element('lesson-storage-notice').hidden = !message;
    }
    function cannotSave() {
        storageNotice('Progress cannot be saved in this browser. You can still finish the lesson, but keep this page open.');
        document.querySelector('.learn-session-footer p').textContent = 'Your progress is available while this page stays open.';
    }

    function progress(label, position, total) {
        text('lesson-position', label);
        element('lesson-progress').max = total;
        element('lesson-progress').value = position;
    }

    function renderWord() {
        var reviewing = state.stage === 'review';
        var missed = engine.missedWordIds(lesson, state);
        var word = reviewing ? words[missed[state.reviewIndex]] : lesson.words[state.learnIndex];
        text('word-stage-label', reviewing ? 'Take another look' : 'Meet the word');
        text('word-heading', wordLabel(word));
        text('word-meaning', word.meaning);
        text('word-example', word.sentence);
        text('word-tip', reviewing ? 'Read the meaning and example again. Then say a sentence of your own.' :
            (lesson.study_tip || 'Say the word aloud. Can you think of another way to use it?'));
        element('previous-word').hidden = reviewing || state.learnIndex === 0;
        text('next-word', reviewing ?
            (state.reviewIndex === missed.length - 1 ? 'Finish lesson' : 'Review next word') :
            (state.learnIndex === lesson.words.length - 1 ? 'Try the questions' : 'Next word'));
        if (reviewing) progress('Review ' + (state.reviewIndex + 1) + ' of ' + missed.length,
            state.reviewIndex + 1, missed.length);
        else progress('Word ' + (state.learnIndex + 1) + ' of ' + lesson.words.length,
            state.learnIndex + 1, lesson.words.length);
    }

    function renderQuestion() {
        var question = lesson.questions[state.questionIndex];
        var answered = state.answers.length > state.questionIndex;
        var selected = state.answers[state.questionIndex];
        var questionStamp = stamp(state);
        text('question-heading', question.prompt);
        var options = element('answer-options');
        while (options.firstChild) options.removeChild(options.firstChild);
        question.option_ids.forEach(function (wordId) {
            var button = document.createElement('button');
            button.type = 'button';
            button.className = 'learn-option';
            button.textContent = optionLabel(question, wordId);
            button.disabled = answered;
            if (answered && wordId === question.word_id) button.classList.add('is-correct');
            if (answered && wordId === selected && wordId !== question.word_id) button.classList.add('is-incorrect');
            if (answered && wordId === selected) button.setAttribute('aria-label', optionLabel(question, wordId) + ', your answer');
            button.addEventListener('click', function () { dispatch({type: 'ANSWER', value: wordId}, questionStamp); });
            options.appendChild(button);
        });
        element('answer-feedback').hidden = !answered;
        element('next-question').hidden = !answered;
        if (answered) {
            text('feedback-heading', selected === question.word_id ? 'That\u2019s right.' :
                'The answer is ' + optionLabel(question, question.word_id) + '.');
            text('feedback-copy', question.feedback);
            element('answer-feedback').classList.toggle('needs-review', selected !== question.word_id);
        }
        text('next-question', state.questionIndex === lesson.questions.length - 1 ? 'See how you did' : 'Next question');
        progress('Question ' + (state.questionIndex + 1) + ' of ' + lesson.questions.length,
            state.questionIndex + 1, lesson.questions.length);
    }

    function renderResults() {
        var missed = engine.missedWordIds(lesson, state);
        element('lesson-review-link').hidden = missed.length === 0;
        text('results-score', engine.score(lesson, state) + ' of ' + lesson.questions.length + ' correct on your first try.');
        text('results-copy', missed.length ?
            'You took another look at ' + missed.length + (missed.length === 1 ? ' word' : ' words') +
                '. Your first-try score stays the same, so you can see what needed practice.' :
            'You answered every question correctly. Try using one of these words or forms today.');
        var list = element('results-words');
        while (list.firstChild) list.removeChild(list.firstChild);
        lesson.words.forEach(function (word) {
            var item = document.createElement('li');
            var name = document.createElement('strong');
            name.textContent = wordLabel(word);
            var status = document.createElement('span');
            status.textContent = missed.indexOf(word.id) === -1 ? 'Correct first time' : 'Reviewed';
            item.appendChild(name);
            item.appendChild(status);
            list.appendChild(item);
        });
        progress('Lesson complete', lesson.words.length, lesson.words.length);
    }

    function render(focusTarget) {
        var stages = ['learn', 'practice', 'review', 'results'];
        var stageIndex = stages.indexOf(state.stage);
        document.querySelectorAll('[data-stage]').forEach(function (step) {
            var index = stages.indexOf(step.dataset.stage);
            step.classList.toggle('is-current', index === stageIndex);
            step.classList.toggle('is-finished', index < stageIndex);
            if (index === stageIndex) step.setAttribute('aria-current', 'step');
            else step.removeAttribute('aria-current');
        });
        element('word-stage').hidden = state.stage !== 'learn' && state.stage !== 'review';
        element('practice-stage').hidden = state.stage !== 'practice';
        element('results-stage').hidden = state.stage !== 'results';
        if (state.stage === 'learn' || state.stage === 'review') renderWord();
        else if (state.stage === 'practice') renderQuestion();
        else renderResults();
        element('lesson-player').hidden = false;
        if (focusTarget) {
            var target = focusTarget === 'answer' ? 'feedback-heading' :
                (state.stage === 'practice' ? 'question-heading' :
                    (state.stage === 'results' ? 'results-heading' : 'word-heading'));
            element(target).focus();
        }
    }

    function dispatch(action, expectedStamp) {
        if (expectedStamp === undefined) expectedStamp = stamp(state);
        if (!memoryOnly) {
            var latest = engine.loadProgress(lesson, getStorage);
            if (latest.available && stamp(latest.state) !== expectedStamp) {
                state = latest.state;
                storageNotice('Your saved place changed in another tab. This is your current lesson.');
                render('stage'); return;
            }
        } else if (stamp(state) !== expectedStamp) { render('stage'); return; }
        state = engine.transition(lesson, state, action);
        if (!engine.saveProgress(lesson, state, getStorage)) { memoryOnly = true; cannotSave(); }
        else if (action.type === 'RESTART' && window.WordierReview) window.WordierReview.markRestart(lesson, getStorage);
        render(action.type === 'ANSWER' ? 'answer' : 'stage');
    }

    function requestRestart() {
        restartStamp = stamp(state);
        element('restart-confirmation').hidden = false;
        element('restart-heading').focus();
    }
    element('previous-word').addEventListener('click', function () { dispatch({type: 'BACK'}); });
    element('next-word').addEventListener('click', function () { dispatch({type: 'NEXT'}); });
    element('next-question').addEventListener('click', function () { dispatch({type: 'NEXT'}); });
    element('restart-request').addEventListener('click', requestRestart);
    element('practise-again').addEventListener('click', requestRestart);
    element('restart-cancel').addEventListener('click', function () {
        element('restart-confirmation').hidden = true;
        element('restart-request').focus();
    });
    element('restart-confirm').addEventListener('click', function () {
        element('restart-confirmation').hidden = true;
        dispatch({type: 'RESTART'}, restartStamp);
    });
    function refreshSavedPlace() {
        if (memoryOnly) return;
        var latest = engine.loadProgress(lesson, getStorage);
        if (latest.available && stamp(latest.state) !== stamp(state)) {
            state = latest.state;
            element('restart-confirmation').hidden = true;
            storageNotice('Your saved place changed in another tab. This is your current lesson.');
            render(false);
        }
    }
    window.addEventListener('pageshow', refreshSavedPlace);
    window.addEventListener('storage', refreshSavedPlace);
    if (!saved.available) cannotSave();
    else if (saved.reset) storageNotice('Your previous saved place could not be opened. This lesson is ready to start again.');
    render(false);
}());
