(function () {
    'use strict';
    var lessons = JSON.parse(document.getElementById('course-lessons-data').textContent);
    var engine = window.WordierLessons;
    var getStorage = function () { return window.localStorage; };

    function refresh() {
        var summary = engine.getCourseProgress(lessons, getStorage);
        summary.entries.forEach(function (entry) {
            var lesson = entry.lesson;
            var saved = entry.progress;
            var card = document.querySelector('[data-lesson-card="' + lesson.id + '"]');
            var status = card.querySelector('[data-lesson-status]');
            var link = card.querySelector('[data-lesson-link]');
            status.classList.remove('is-complete');
            if (!saved.found) {
                status.textContent = 'Not started';
                link.textContent = 'Start lesson';
            } else if (saved.state.stage === 'results') {
                status.textContent = 'Completed \u00b7 ' + engine.score(lesson, saved.state) +
                    '/' + lesson.questions.length + ' first try';
                status.classList.add('is-complete');
                link.textContent = 'View your result';
            } else {
                var state = saved.state;
                var label = state.stage === 'learn' ? 'Learning word ' + (state.learnIndex + 1) :
                    (state.stage === 'practice' ? 'Question ' + (state.questionIndex + 1) : 'Reviewing words');
                status.textContent = 'In progress \u00b7 ' + label;
                link.textContent = 'Continue lesson';
            }
        });
        document.querySelectorAll('[data-set-id]').forEach(function (group) {
            var members = summary.entries.filter(function (entry) {
                return entry.lesson.set_id === group.dataset.setId;
            });
            var completed = members.filter(function (entry) {
                return entry.progress.found && entry.progress.state.stage === 'results';
            }).length;
            var status = group.querySelector('[data-set-progress]');
            status.textContent = completed + ' of ' + members.length + ' lessons complete.';
            status.classList.toggle('is-complete', completed === members.length);
        });
        var progress = document.getElementById('course-completion');
        progress.max = summary.total;
        progress.value = summary.completed;
        document.getElementById('course-progress-copy').textContent =
            summary.completed + ' of ' + summary.total + ' lessons complete.';
        var heading = document.getElementById('course-progress-heading');
        var nextLink = document.getElementById('course-continue');
        if (window.WordierCourseRecommendation) {
            var recommendation = window.WordierCourseRecommendation.recommend(lessons, summary, getStorage);
            heading.textContent = recommendation.heading;
            nextLink.textContent = recommendation.label;
            nextLink.href = recommendation.href;
            document.getElementById('course-next-copy').textContent = recommendation.reason;
        } else if (!summary.nextLesson) {
            heading.textContent = 'You\u2019ve finished every lesson.';
            nextLink.textContent = 'Review your lessons';
            nextLink.href = '#lesson-list';
        } else {
            heading.textContent = summary.continuing ? 'Pick up where you left off.' :
                (summary.completed ? 'Ready for your next five words?' : 'Ready for your first lesson?');
            nextLink.textContent = (summary.continuing ? 'Continue lesson ' : 'Start lesson ') +
                summary.nextLesson.number;
            nextLink.href = summary.nextLesson.url;
        }
        var notice = document.getElementById('course-storage-notice');
        notice.hidden = summary.available;
        notice.textContent = summary.available ? '' : 'Progress cannot be saved in this browser. You can still take a lesson.';
    }
    refresh();
    // Refresh on return, including browser back/forward cache and another tab.
    window.addEventListener('pageshow', refresh);
    window.addEventListener('storage', refresh);
}());
