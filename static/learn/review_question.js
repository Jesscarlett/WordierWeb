(function (root, factory) {
    if (typeof module === 'object' && module.exports) module.exports = factory();
    else root.WordierReviewQuestion = factory();
}(typeof window !== 'undefined' ? window : this, function () {
    'use strict';
    function label(item, id) {
        var word = item.lesson.words.find(function (word) { return word.id === id; });
        return item.question.option_labels && item.question.option_labels[String(id)] || word.display_word || word.word;
    }
    function render(document, item, state) {
        function element(id) { return document.getElementById(id); }
        function text(id, value) { element(id).textContent = value; }
        var question = item.question;
        text('review-position', 'Question ' + (state.position + 1) + ' of ' + state.total);
        element('review-progress').max = state.total;
        element('review-progress').value = state.position + 1;
        text('review-question-label', item.lesson.practice_label || 'Choose the best word or phrase');
        text('review-question-heading', question.prompt);
        element('review-reading').hidden = !item.lesson.reading;
        if (item.lesson.reading) {
            text('review-reading-title', item.lesson.reading.title);
            text('review-reading-copy', item.lesson.reading.text);
        }
        var options = element('review-options');
        while (options.firstChild) options.removeChild(options.firstChild);
        question.option_ids.forEach(function (id) {
            var button = document.createElement('button');
            button.type = 'button'; button.className = 'learn-option'; button.textContent = label(item, id);
            button.disabled = state.answered;
            if (state.answered && id === question.word_id) button.classList.add('is-correct');
            if (state.answered && id === state.selected && id !== question.word_id) button.classList.add('is-incorrect');
            if (state.answered && id === state.selected) button.setAttribute('aria-label', label(item, id) + ', your answer');
            button.addEventListener('click', function () { state.onAnswer(id); });
            options.appendChild(button);
        });
        element('review-feedback').hidden = !state.answered;
        element('review-next').hidden = !state.answered;
        if (state.answered) {
            text('review-feedback-heading', state.selected === question.word_id ? 'That’s right.' : 'The answer is ' + label(item, question.word_id) + '.');
            text('review-feedback-copy', question.feedback);
            text('review-example', item.word.sentence);
            element('review-feedback').classList.toggle('needs-review', state.selected !== question.word_id);
        }
        element('review-lesson-link').href = item.lesson.url;
        text('review-lesson-link', 'Lesson ' + item.lesson.number + ': ' + item.lesson.title);
        text('review-next', state.position === state.total - 1 ? 'Finish review' : 'Next question');
    }
    return {render: render, label: label};
}));
