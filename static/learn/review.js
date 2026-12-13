(function () {
    'use strict';
    var lessons = JSON.parse(document.getElementById('review-lessons-data').textContent);
    var engine = window.WordierReview;
    var getStorage = function () { return window.localStorage; };
    var loaded = engine.load(lessons, getStorage);
    var state = loaded.state, memoryOnly = false, renderedStamp, showCompleted = false;
    function element(id) { return document.getElementById(id); }
    function text(id, value) { element(id).textContent = value; }
    function stamp(session) { return JSON.stringify(session); }
    function notice(message) { text('review-notice', message); element('review-notice').hidden = !message; }
    function render(focus) {
        var view = engine.view(lessons, state, getStorage);
        var session = state.session;
        if (session && !session.items.every(function (ref) {
            return view.items.some(function (item) { return item.key === ref.key && item.token === ref.token; });
        })) {
            state.session = null;
            notice('Your lesson answers have changed. Start a fresh review from the updated list.');
            render(focus); return;
        }
        if (session && session.done && !showCompleted) session = null;
        var active = session && !session.done;
        element('review-intro').hidden = !!session;
        element('review-question-stage').hidden = !active;
        element('review-results').hidden = !session || !session.done;
        if (!session) {
            var hasHistory = view.items.length || Object.keys(state.words).length;
            text('review-intro-heading', !view.available ? 'Saved lesson progress is unavailable.' : view.queue.length ? 'A few words to revisit.' :
                (hasHistory ? 'You’re all caught up.' : 'Your review list starts here.'));
            text('review-queue-copy', view.queue.length + (view.queue.length === 1 ? ' word is' : ' words are') + ' ready to review.');
            text('review-empty-copy', !view.available ? 'Open this page in the browser where your lesson progress is saved, and allow access to browser storage.' : view.queue.length ? 'Start with up to five questions. You can leave and return to the same session.' :
                (hasHistory ? 'Your review list is clear. Try another lesson when you are ready.' :
                    'Words appear here after a missed answer in a lesson or mixed review. Try either activity, then return for a little more practice.'));
            element('review-start').hidden = !view.queue.length;
        } else if (active) {
            var ref = session.items[session.position];
            var item = view.items.find(function (candidate) { return candidate.key === ref.key && candidate.token === ref.token; });
            // A source lesson may have changed in another tab since the last render.
            if (!item) { state.session = null; notice('Your lesson answers have changed. Start a fresh review from the updated list.'); render(focus); return; }
            var questionStamp = stamp(session);
            window.WordierReviewQuestion.render(document, item, {
                position: session.position, total: session.items.length,
                answered: session.answers.length > session.position,
                selected: session.answers[session.position],
                onAnswer: function (id) { dispatch({type: 'ANSWER', value: id}, questionStamp); }
            });
        } else {
            var correct = session.items.reduce(function (total, ref, index) {
                var item = view.items.find(function (candidate) { return candidate.key === ref.key; });
                return total + (item && item.question.word_id === session.answers[index] ? 1 : 0);
            }, 0);
            text('review-score', correct + ' of ' + session.items.length + ' correct in this review.');
            text('review-results-copy', view.queue.length ? view.queue.length + (view.queue.length === 1 ? ' word remains' : ' words remain') + ' in your review list.' : 'Your review list is clear. You’re all caught up.');
            element('review-another').hidden = !view.queue.length;
        }
        renderedStamp = stamp(state.session);
        element('review-player').hidden = false;
        if (focus) element(active ? (focus === 'answer' ? 'review-feedback-heading' : 'review-question-heading') :
            (session ? 'review-results-heading' : 'review-intro-heading')).focus();
    }
    function dispatch(action, expectedStamp) {
        if (expectedStamp === undefined) expectedStamp = renderedStamp;
        if (!memoryOnly) {
            var latest = engine.load(lessons, getStorage);
            if (stamp(latest.state.session) !== expectedStamp) {
                state = latest.state;
                notice('Your review changed in another tab. This is your current saved place.');
                render(true); return;
            }
            state = latest.state;
        } else if (stamp(state.session) !== expectedStamp) {
            render(true); return;
        }
        state = engine.transition(lessons, state, action, getStorage);
        showCompleted = !!(state.session && state.session.done);
        if (!engine.save(lessons[0].collection_id, state, getStorage)) {
            memoryOnly = true;
            notice('Review progress cannot be saved in this browser. You can finish this session while this page stays open.');
            document.querySelector('.learn-review-footer').textContent = 'This review is available while this page stays open.';
        }
        render(action.type === 'ANSWER' ? 'answer' : true);
    }
    element('review-start').addEventListener('click', function () { dispatch({type: 'START'}); });
    element('review-another').addEventListener('click', function () { dispatch({type: 'START'}); });
    element('review-next').addEventListener('click', function () { dispatch({type: 'NEXT'}); });
    function refresh() {
        if (memoryOnly) return;
        loaded = engine.load(lessons, getStorage); state = loaded.state; showCompleted = false;
        if (loaded.reset) notice('Your lesson answers or review have changed. This is the current review list.');
        render(false);
    }
    window.addEventListener('pageshow', refresh);
    window.addEventListener('storage', refresh);
    if (!loaded.available) notice('Your saved lesson answers could not be read. Review needs access to this browser’s saved progress.');
    else if (loaded.reset) notice('The previous review session could not be resumed. Your lesson results are unchanged; you can start a new review.');
    render(false);
}());
