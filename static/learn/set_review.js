(function () {
    'use strict';
    var lessons = JSON.parse(document.getElementById('set-review-lessons-data').textContent);
    var set = JSON.parse(document.getElementById('set-review-data').textContent);
    var engine = window.WordierSetReview;
    var getStorage = function () { return window.localStorage; };
    var loaded = engine.load(set, lessons, getStorage);
    var state = loaded.state, memoryOnly = !loaded.available, renderedStamp;
    function element(id) { return document.getElementById(id); }
    function text(id, value) { element(id).textContent = value; }
    function stamp(value) { return JSON.stringify(value); }
    function notice(message) { text('review-notice', message); element('review-notice').hidden = !message; }
    function render(focus) {
        var session = state.session, active = session && !session.done;
        element('review-intro').hidden = !!session;
        element('review-question-stage').hidden = !active;
        element('review-results').hidden = !session || !session.done;
        if (active) {
            var questionStamp = stamp(state);
            window.WordierReviewQuestion.render(document, engine.findItem(lessons, session.items[session.position]), {
                position: session.position, total: 10,
                answered: session.answers.length > session.position,
                selected: session.answers[session.position],
                onAnswer: function (id) { dispatch({type: 'ANSWER', value: id}, questionStamp); }
            });
        } else if (session) {
            text('review-score', engine.score(session) + ' of 10 correct in this mixed review.');
            text('set-review-best', 'Best mixed-review score for this set: ' + state.best + ' of 10.');
            var missed = session.items.filter(function (ref, index) { return session.answers[index] !== ref.wordId; });
            element('set-review-tricky-link').hidden = !missed.length;
            text('set-review-summary', missed.length ? 'Take another look at these words and forms in their lessons:' :
                'You answered every question correctly. Try another mixed review to practise more of this set.');
            var list = element('set-review-missed');
            while (list.firstChild) list.removeChild(list.firstChild);
            missed.forEach(function (ref) {
                var item = engine.findItem(lessons, ref), row = document.createElement('li');
                var link = document.createElement('a');
                link.textContent = (item.word.display_word || item.word.word) + ' — Lesson ' + item.lesson.number;
                link.href = item.lesson.url; row.appendChild(link); list.appendChild(row);
            });
        }
        renderedStamp = stamp(state);
        element('review-player').hidden = false;
        if (focus) element(active ? (focus === 'answer' ? 'review-feedback-heading' : 'review-question-heading') :
            (session ? 'review-results-heading' : 'review-intro-heading')).focus();
    }
    function dispatch(action, expectedStamp) {
        if (expectedStamp === undefined) expectedStamp = renderedStamp;
        if (!memoryOnly) {
            var latest = engine.load(set, lessons, getStorage);
            if (stamp(latest.state) !== expectedStamp) {
                state = latest.state; notice('This mixed review changed in another tab. Here is your current saved place.');
                render(true); return;
            }
            state = latest.state;
        } else if (stamp(state) !== expectedStamp) { render(true); return; }
        state = engine.transition(lessons, state, action);
        if (!engine.save(set, state, getStorage)) {
            memoryOnly = true;
            notice('This mixed review cannot be saved. You can finish it while this page stays open.');
            document.querySelector('.learn-review-footer').textContent = 'This mixed review is available while this page stays open.';
        }
        render(action.type === 'ANSWER' ? 'answer' : true);
    }
    element('review-start').addEventListener('click', function () { dispatch({type: 'START'}); });
    element('review-another').addEventListener('click', function () { dispatch({type: 'START'}); });
    element('review-next').addEventListener('click', function () { dispatch({type: 'NEXT'}); });
    function refresh() {
        if (memoryOnly) return;
        loaded = engine.load(set, lessons, getStorage); state = loaded.state;
        if (loaded.reset) notice('The previous mixed review could not be resumed. Start a fresh session for this set.');
        render(false);
    }
    window.addEventListener('pageshow', refresh);
    window.addEventListener('storage', refresh);
    if (!loaded.available) notice('Mixed-review progress is unavailable in this browser. You can still practise while this page stays open.');
    else if (loaded.reset) notice('The previous mixed review could not be resumed. Start a fresh session for this set.');
    render(false);
}());
