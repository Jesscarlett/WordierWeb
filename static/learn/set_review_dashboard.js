(function () {
    'use strict';
    var lessons = JSON.parse(document.getElementById('course-lessons-data').textContent);
    function refresh() {
        document.querySelectorAll('[data-set-id]').forEach(function (group) {
            var members = lessons.filter(function (lesson) { return lesson.set_id === group.dataset.setId; });
            var set = {id: group.dataset.setId, collection_id: members[0].collection_id};
            var result = window.WordierSetReview.load(set, members, function () { return window.localStorage; });
            var state = result.state, status = group.querySelector('[data-set-review-status]');
            var link = group.querySelector('[data-set-review-link]');
            var active = state.session && !state.session.done;
            link.textContent = active ? 'Continue mixed review' : (state.completed ? 'Try another mixed review' : 'Start mixed review');
            status.textContent = !result.available ? '10 questions. Your review score cannot be read in this browser.' :
                (active ? 'Mixed review in progress · Question ' + (state.session.position + 1) + ' of 10.' :
                    (state.completed ? 'Last mixed review: ' + state.last + '/10 · Best: ' + state.best + '/10.' :
                        '10 questions · Two from each lesson.'));
        });
    }
    refresh(); window.addEventListener('pageshow', refresh); window.addEventListener('storage', refresh);
}());
