(function (root, factory) {
    if (typeof module === 'object' && module.exports) module.exports = factory();
    else root.WordierSetReview = factory();
}(typeof window !== 'undefined' ? window : this, function () {
    'use strict';
    function storageKey(set) { return 'wordier.set-review.v1.' + set.collection_id + '.' + set.id; }
    function signature(lessons) {
        return JSON.stringify(lessons.map(function (lesson) {
            return [lesson.id, lesson.revision, lesson.questions.map(function (question) {
                return [question.word_id, question.option_ids];
            })];
        }));
    }
    function natural(value) { return Number.isSafeInteger(value) && value >= 0 && value < 1000000000; }
    function score(session) {
        return session.items.reduce(function (total, ref, index) {
            return total + (session.answers[index] === ref.wordId ? 1 : 0);
        }, 0);
    }
    function fresh(lessons) {
        return {version: 1, signature: signature(lessons), completed: 0, best: null, last: null, order: null,
            session: null, mistakeSequence: 0, mistakes: {}};
    }
    function findItem(lessons, ref) {
        var lesson = lessons.find(function (lesson) { return lesson.id === ref.lessonId; });
        if (!lesson) return null;
        var question = lesson.questions.find(function (question) { return question.word_id === ref.wordId; });
        var word = lesson.words.find(function (word) { return word.id === ref.wordId; });
        return question && word ? {lesson: lesson, question: question, word: word} : null;
    }
    function validScore(value) { return Number.isInteger(value) && value >= 0 && value <= 10; }
    function restore(lessons, raw) {
        var state = fresh(lessons);
        if (!raw || raw.version !== 1 || raw.signature !== state.signature || !natural(raw.completed)) return state;
        if (raw.completed === 0 ? raw.best !== null || raw.last !== null :
                !validScore(raw.best) || !validScore(raw.last) || raw.best < raw.last) return state;
        state.completed = raw.completed; state.best = raw.best; state.last = raw.last;
        var legacyMistakes = raw.mistakes === undefined;
        if (!legacyMistakes && natural(raw.mistakeSequence) && raw.mistakes &&
                typeof raw.mistakes === 'object' && !Array.isArray(raw.mistakes)) {
            state.mistakeSequence = raw.mistakeSequence;
            lessons.forEach(function (lesson) {
                lesson.questions.forEach(function (question) {
                    var id = lesson.id + '/' + question.word_id, record = raw.mistakes[id];
                    if (record && question.option_ids.indexOf(record.answer) !== -1 && record.answer !== question.word_id &&
                            natural(record.serial) && record.serial > 0 && record.serial <= state.mistakeSequence) {
                        state.mistakes[id] = {answer: record.answer, serial: record.serial};
                    }
                });
            });
        }
        if (raw.order !== null) {
            if (!raw.order || typeof raw.order !== 'object' || Array.isArray(raw.order)) return fresh(lessons);
            var order = {};
            if (!lessons.every(function (lesson) {
                var ids = raw.order[lesson.id];
                if (!Array.isArray(ids) || ids.length !== 5 || new Set(ids).size !== 5 ||
                        !ids.every(function (id) { return lesson.questions.some(function (question) { return question.word_id === id; }); })) return false;
                order[lesson.id] = ids.slice(); return true;
            })) return fresh(lessons);
            state.order = order;
        }
        var saved = raw.session;
        if (!saved) return state;
        if (!state.order || !Array.isArray(saved.items) || saved.items.length !== 10 ||
                !Array.isArray(saved.answers) || saved.answers.length > 10 ||
                !natural(saved.position) || saved.position >= 10 || typeof saved.done !== 'boolean') return state;
        var seen = {}, counts = {}, refs = [];
        if (!saved.items.every(function (ref) {
            if (!ref || typeof ref.lessonId !== 'string' || !Number.isInteger(ref.wordId)) return false;
            var id = ref.lessonId + '/' + ref.wordId;
            if (seen[id] || !findItem(lessons, ref)) return false;
            seen[id] = true; counts[ref.lessonId] = (counts[ref.lessonId] || 0) + 1;
            refs.push({lessonId: ref.lessonId, wordId: ref.wordId}); return true;
        }) || !lessons.every(function (lesson) { return counts[lesson.id] === 2; })) return state;
        if (!saved.answers.every(function (answer, index) {
            return findItem(lessons, refs[index]).question.option_ids.indexOf(answer) !== -1;
        })) return state;
        if (saved.done ? saved.answers.length !== 10 || saved.position !== 9 || state.completed === 0 :
                saved.answers.length < saved.position || saved.answers.length > saved.position + 1) return state;
        var session = {items: refs, position: saved.position, answers: saved.answers.slice(), done: saved.done};
        if (session.done && state.last !== score(session)) return state;
        state.session = session;
        // Older mixed reviews saved only their current session. Import its
        // available missed answers without changing its score or saved place.
        if (legacyMistakes) {
            state.mistakeSequence = session.answers.length;
            session.answers.forEach(function (answer, index) {
                var ref = session.items[index];
                if (answer !== ref.wordId) state.mistakes[ref.lessonId + '/' + ref.wordId] = {answer: answer, serial: index + 1};
            });
        }
        return state;
    }
    function shuffle(values, random) {
        var copy = values.slice();
        for (var i = copy.length - 1; i > 0; i--) {
            var j = Math.floor(random() * (i + 1)), value = copy[i]; copy[i] = copy[j]; copy[j] = value;
        }
        return copy;
    }
    function load(set, lessons, getStorage) {
        var raw = null, encoded = null, available = true, reset = false;
        try {
            encoded = getStorage().getItem(storageKey(set));
            if (encoded !== null) {
                try { raw = JSON.parse(encoded); } catch (error) { reset = true; }
            }
        } catch (error) { available = false; }
        var state = restore(lessons, raw);
        if (encoded !== null && (!raw || raw.signature !== state.signature ||
                raw.version !== 1 || (raw.session && !state.session) || raw.completed !== state.completed ||
                raw.best !== state.best || raw.last !== state.last || (raw.order && !state.order))) reset = true;
        return {state: state, available: available, reset: reset};
    }
    function transition(lessons, current, action, random) {
        var state = restore(lessons, current), session = state.session;
        random = random || Math.random;
        if (action.type === 'START') {
            if (session && !session.done) return state;
            if (!state.order) {
                state.order = {};
                lessons.forEach(function (lesson) {
                    state.order[lesson.id] = shuffle(lesson.questions.map(function (question) { return question.word_id; }), random);
                });
            }
            var order = shuffle(lessons, random), refs = [];
            for (var round = 0; round < 2; round++) order.forEach(function (lesson) {
                refs.push({lessonId: lesson.id, wordId: state.order[lesson.id][(state.completed * 2 + round) % 5]});
            });
            state.session = {items: refs, position: 0, answers: [], done: false};
        } else if (session && !session.done) {
            var item = findItem(lessons, session.items[session.position]);
            if (action.type === 'ANSWER' && session.answers.length === session.position &&
                    item.question.option_ids.indexOf(action.value) !== -1) {
                session.answers.push(action.value);
                state.mistakeSequence++;
                var id = item.lesson.id + '/' + item.word.id;
                if (action.value === item.question.word_id) delete state.mistakes[id];
                else state.mistakes[id] = {answer: action.value, serial: state.mistakeSequence};
            }
            else if (action.type === 'NEXT' && session.answers.length > session.position) {
                if (session.position === 9) {
                    session.done = true; state.completed++;
                    state.last = score(session);
                    state.best = state.best === null ? state.last : Math.max(state.best, state.last);
                } else session.position++;
            }
        }
        return state;
    }
    function save(set, state, getStorage) {
        try { getStorage().setItem(storageKey(set), JSON.stringify(state)); return true; }
        catch (error) { return false; }
    }
    return {storageKey: storageKey, load: load, transition: transition, save: save, findItem: findItem, score: score};
}));
