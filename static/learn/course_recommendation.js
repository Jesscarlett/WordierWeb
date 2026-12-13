(function (root, factory) {
    if (typeof module === 'object' && module.exports) module.exports = factory(require('./review_state'), require('./set_review_state'));
    else root.WordierCourseRecommendation = factory(root.WordierReview, root.WordierSetReview);
}(typeof window !== 'undefined' ? window : this, function (reviewEngine, mixedEngine) {
    'use strict';
    function recommend(lessons, summary, getStorage) {
        var next = summary.nextLesson;
        if (summary.continuing) return {heading: 'Pick up where you left off.', label: 'Continue lesson ' + next.number,
            href: next.url, reason: 'Return to your saved place in ' + next.title + '.'};
        var review = reviewEngine.load(lessons, getStorage);
        var reviewUrl = '/learn/' + lessons[0].collection_id + '/review/';
        if (review.state.session && !review.state.session.done) return {heading: 'Finish your short review.',
            label: 'Continue tricky-word review', href: reviewUrl, reason: 'Your question and feedback are saved where you left them.'};
        var groups = {};
        lessons.forEach(function (lesson) { (groups[lesson.set_id] || (groups[lesson.set_id] = [])).push(lesson); });
        var sets = Object.keys(groups).map(function (id) {
            var members = groups[id], first = members[0];
            return {members: members, number: first.set_number || Math.floor((first.number - 1) / 5) + 1,
                href: '/learn/' + first.collection_id + '/sets/' + id + '/review/',
                state: mixedEngine.load({id: id, collection_id: first.collection_id}, members, getStorage).state};
        });
        var active = sets.find(function (set) { return set.state.session && !set.state.session.done; });
        if (active) return {heading: 'Your mixed review is waiting.', label: 'Continue Set ' + active.number + ' review',
            href: active.href, reason: 'Pick up at question ' + (active.state.session.position + 1) + ' of 10.'};
        if (review.queue.length) return {heading: 'A few words are ready to revisit.',
            label: 'Review ' + review.queue.length + (review.queue.length === 1 ? ' tricky word' : ' tricky words'),
            href: reviewUrl, reason: 'Practise missed answers in a short review of up to five questions.'};
        var ready = sets.find(function (set) {
            return !set.state.completed && set.members.every(function (lesson) {
                return summary.entries.some(function (entry) {
                    return entry.lesson.id === lesson.id && entry.progress.found && entry.progress.state.stage === 'results';
                });
            });
        });
        if (ready) return {heading: next ? 'Bring Set ' + ready.number + ' together.' : 'You\u2019ve finished every lesson.',
            label: 'Review Set ' + ready.number, href: ready.href, reason: 'Try ten mixed questions from the five lessons you have finished.'};
        if (!next) return {heading: 'You\u2019ve finished every lesson.', label: 'Choose a set to practise', href: '#lesson-list',
            reason: 'You can revisit any lesson or mixed review when you like.'};
        return {heading: summary.completed ? 'Ready for your next five words?' : 'Ready for your first lesson?',
            label: 'Start lesson ' + next.number, href: next.url, reason: 'Five words, five questions and feedback as you go.'};
    }
    return {recommend: recommend};
}));
