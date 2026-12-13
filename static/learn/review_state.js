/* Review history is separate from lesson attempts and their first-try scores. */
(function (root, factory) {
    if (typeof module === 'object' && module.exports) module.exports = factory(require('./lesson_state'), require('./set_review_state'));
    else root.WordierReview = factory(root.WordierLessons, root.WordierSetReview);
}(typeof window !== 'undefined' ? window : this, function (lessonsEngine, mixedEngine) {
    'use strict';
    function fresh() { return {version: 1, sequence: 0, words: {}, session: null}; }
    function storageKey(collectionId) { return 'wordier.review.v1.' + collectionId; }
    function epochKey(lesson) { return 'wordier.review.epoch.v1.' + lesson.collection_id + '.' + lesson.id; }
    function natural(value) { return Number.isSafeInteger(value) && value >= 0; }
    function key(lesson, wordId) { return lesson.id + '/' + wordId; }
    function mixedKey(lesson, wordId) { return 'mixed/' + lesson.set_id + '/' + key(lesson, wordId); }

    function sources(lessons, getStorage) {
        var items = [], available = true;
        function add(lesson, question, originKey, token) {
            var id = key(lesson, question.word_id);
            var item = items.find(function (candidate) { return candidate.key === id; });
            if (!item) {
                item = {key: id, lesson: lesson, question: question,
                    word: lesson.words.find(function (word) { return word.id === question.word_id; }), origins: []};
                items.push(item);
            }
            item.origins.push({key: originKey, token: token});
        }
        lessons.forEach(function (lesson) {
            var progress = lessonsEngine.loadProgress(lesson, getStorage);
            available = available && progress.available;
            if (!progress.found) return;
            var epoch = 0;
            try {
                var raw = getStorage().getItem(epochKey(lesson));
                if (raw !== null && /^\d+$/.test(raw) && natural(Number(raw))) epoch = Number(raw);
            } catch (error) { available = false; }
            lesson.questions.forEach(function (question, index) {
                if (index >= progress.state.answers.length || progress.state.answers[index] === question.word_id) return;
                add(lesson, question, key(lesson, question.word_id), [lesson.revision, epoch, progress.state.answers[index]].join(':'));
            });
        });
        if (mixedEngine) {
            var groups = {};
            lessons.forEach(function (lesson) {
                if (lesson.set_id) (groups[lesson.set_id] || (groups[lesson.set_id] = [])).push(lesson);
            });
            Object.keys(groups).forEach(function (setId) {
                var members = groups[setId];
                if (members.length !== 5) return;
                var result = mixedEngine.load({id: setId, collection_id: members[0].collection_id}, members, getStorage);
                available = available && result.available;
                members.forEach(function (lesson) {
                    lesson.questions.forEach(function (question) {
                        var mistake = result.state.mistakes[key(lesson, question.word_id)];
                        if (mistake) add(lesson, question, mixedKey(lesson, question.word_id),
                            [lesson.revision, mistake.serial, mistake.answer].join(':'));
                    });
                });
            });
        }
        items.forEach(function (item) {
            // Keep the original lesson-only token compatible with saved reviews.
            item.token = item.origins.length === 1 ? (item.origins[0].key === item.key ? item.origins[0].token :
                'mixed:' + JSON.stringify(item.origins[0])) : 'combined:' + JSON.stringify(item.origins);
        });
        return {items: items, available: available};
    }

    function restoreSession(raw, items) {
        if (!raw || !Array.isArray(raw.items) || !raw.items.length || raw.items.length > 5 ||
                !Array.isArray(raw.answers) || raw.answers.length > raw.items.length ||
                !natural(raw.position) || raw.position >= raw.items.length || typeof raw.done !== 'boolean') return null;
        var seen = {}, refs = [];
        if (!raw.items.every(function (ref) {
            if (!ref || typeof ref.key !== 'string' || seen[ref.key]) return false;
            var item = items.find(function (candidate) { return candidate.key === ref.key && candidate.token === ref.token; });
            if (!item) return false;
            seen[ref.key] = true;
            refs.push({key: item.key, token: item.token});
            return true;
        })) return null;
        if (!raw.answers.every(function (answer, index) {
            return items.find(function (item) { return item.key === refs[index].key; }).question.option_ids.indexOf(answer) !== -1;
        })) return null;
        if (raw.done ? (raw.answers.length !== refs.length || raw.position !== refs.length - 1) :
                (raw.answers.length < raw.position || raw.answers.length > raw.position + 1)) return null;
        return {items: refs, position: raw.position, answers: raw.answers.slice(), done: raw.done};
    }

    function sanitise(raw, lessons, items) {
        var state = fresh();
        if (!raw || raw.version !== 1 || !natural(raw.sequence) || !raw.words ||
                typeof raw.words !== 'object' || Array.isArray(raw.words)) return state;
        state.sequence = raw.sequence;
        lessons.forEach(function (lesson) {
            lesson.words.forEach(function (word) {
                [key(lesson, word.id), mixedKey(lesson, word.id)].forEach(function (id) {
                    var record = raw.words[id];
                    if (record && typeof record.token === 'string' && record.token.length <= 100 &&
                        typeof record.correct === 'boolean' && natural(record.lastSeen) && record.lastSeen <= state.sequence) {
                        state.words[id] = {token: record.token, correct: record.correct, lastSeen: record.lastSeen};
                    }
                });
            });
        });
        state.session = restoreSession(raw.session, items);
        return state;
    }

    function viewFromSource(state, source) {
        function pendingOrigins(item) {
            return item.origins.filter(function (origin) {
                var record = state.words[origin.key];
                return !record || record.token !== origin.token || !record.correct;
            });
        }
        var queue = source.items.filter(function (item) { return pendingOrigins(item).length; });
        function lastSeen(item) {
            return Math.min.apply(null, pendingOrigins(item).map(function (origin) {
                var record = state.words[origin.key];
                return record && record.token === origin.token ? record.lastSeen : 0;
            }));
        }
        queue.sort(function (a, b) { return lastSeen(a) - lastSeen(b); });
        return {state: state, items: source.items, queue: queue, available: source.available};
    }

    function view(lessons, state, getStorage) {
        return viewFromSource(state, sources(lessons, getStorage));
    }

    function load(lessons, getStorage) {
        var source = sources(lessons, getStorage), raw = null, reset = false, available = source.available;
        try {
            var encoded = getStorage().getItem(storageKey(lessons[0].collection_id));
            if (encoded !== null) {
                try { raw = JSON.parse(encoded); } catch (error) { reset = true; }
                if (!raw || raw.version !== 1 || !natural(raw.sequence)) reset = true;
            }
        } catch (error) { available = false; }
        var state = sanitise(raw, lessons, source.items);
        if (raw && raw.session && !state.session) reset = true;
        var result = viewFromSource(state, source);
        result.available = available && result.available;
        result.reset = reset;
        return result;
    }

    function transition(lessons, current, action, getStorage) {
        var source = sources(lessons, getStorage);
        var state = sanitise(current, lessons, source.items);
        var session = state.session;
        if (action.type === 'START') {
            // Starting a new session must not replace an unfinished one.
            if (session && !session.done) return state;
            var queue = viewFromSource(state, source).queue;
            state.session = queue.length ? {items: queue.slice(0, 5).map(function (item) {
                return {key: item.key, token: item.token};
            }), position: 0, answers: [], done: false} : null;
        } else if (session && !session.done) {
            var item = source.items.find(function (candidate) { return candidate.key === session.items[session.position].key; });
            if (action.type === 'ANSWER' && session.answers.length === session.position &&
                    item.question.option_ids.indexOf(action.value) !== -1) {
                session.answers.push(action.value);
                state.sequence++;
                item.origins.forEach(function (origin) {
                    var previous = state.words[origin.key];
                    if (action.value === item.question.word_id || !previous || previous.token !== origin.token || !previous.correct) {
                        state.words[origin.key] = {token: origin.token, correct: action.value === item.question.word_id, lastSeen: state.sequence};
                    }
                });
            } else if (action.type === 'NEXT' && session.answers.length > session.position) {
                if (session.position === session.items.length - 1) session.done = true;
                else session.position++;
            }
        }
        return state;
    }

    function save(collectionId, state, getStorage) {
        try { getStorage().setItem(storageKey(collectionId), JSON.stringify(state)); return true; }
        catch (error) { return false; }
    }

    function markRestart(lesson, getStorage) {
        try {
            var raw = getStorage().getItem(epochKey(lesson));
            var epoch = raw !== null && /^\d+$/.test(raw) && natural(Number(raw)) ? Number(raw) : 0;
            getStorage().setItem(epochKey(lesson), String(epoch + 1));
            return true;
        } catch (error) { return false; }
    }

    return {storageKey: storageKey, epochKey: epochKey, load: load, view: view, transition: transition, save: save, markRestart: markRestart};
}));
