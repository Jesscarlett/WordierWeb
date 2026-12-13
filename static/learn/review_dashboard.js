(function () {
    'use strict';
    var lessons = JSON.parse(document.getElementById('course-lessons-data').textContent);
    function refresh() {
        var result = window.WordierReview.load(lessons, function () { return window.localStorage; });
        var button = document.getElementById('course-review-link');
        var copy = document.getElementById('course-review-copy');
        var continuing = result.state.session && !result.state.session.done;
        button.textContent = continuing ? 'Continue review' : 'Review tricky words';
        copy.textContent = !result.available ? 'Review needs access to saved lesson answers in this browser.' :
            (result.queue.length ? result.queue.length + (result.queue.length === 1 ? ' word is' : ' words are') + ' ready for a little more practice.' :
                (result.items.length ? 'Your review list is clear. Keep learning at your own pace.' : 'Missed answers from lessons and mixed reviews will appear here.'));
    }
    refresh();
    window.addEventListener('pageshow', refresh);
    window.addEventListener('storage', refresh);
}());
