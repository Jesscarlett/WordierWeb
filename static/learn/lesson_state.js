/* Shared lesson behaviour; lesson content is supplied by the collection. */
(function (root, factory) {
    if (typeof module === 'object' && module.exports) {
        module.exports = factory();
    } else {
        root.WordierLessons = factory();
    }
}(typeof window !== 'undefined' ? window : this, function () {
    'use strict';

    function createState(lesson) {
        return {
            version: 1,
            lessonId: lesson.id,
            revision: lesson.revision,
            stage: 'learn',
            learnIndex: 0,
            questionIndex: 0,
            answers: [],
            reviewIndex: 0,
        };
    }

    function missedWordIds(lesson, state) {
        return lesson.questions.filter(function (question, index) {
            return index < state.answers.length && state.answers[index] !== question.word_id;
        }).map(function (question) { return question.word_id; });
    }

    function score(lesson, state) {
        return lesson.questions.reduce(function (total, question, index) {
            return total + (state.answers[index] === question.word_id ? 1 : 0);
        }, 0);
    }

    function restoreState(lesson, saved) {
        if (!saved || typeof saved !== 'object' || Array.isArray(saved) ||
                saved.version !== 1 || saved.lessonId !== lesson.id ||
                saved.revision !== lesson.revision ||
                ['learn', 'practice', 'review', 'results'].indexOf(saved.stage) === -1 ||
                !Number.isInteger(saved.learnIndex) || saved.learnIndex < 0 ||
                saved.learnIndex >= lesson.words.length ||
                !Number.isInteger(saved.questionIndex) || saved.questionIndex < 0 ||
                saved.questionIndex >= lesson.questions.length ||
                !Number.isInteger(saved.reviewIndex) || saved.reviewIndex < 0 ||
                !Array.isArray(saved.answers) || saved.answers.length > lesson.questions.length) {
            return null;
        }
        if (!saved.answers.every(function (answer, index) {
            return lesson.questions[index].option_ids.indexOf(answer) !== -1;
        })) {
            return null;
        }
        if (saved.stage === 'learn') {
            if (saved.answers.length || saved.questionIndex !== 0 || saved.reviewIndex !== 0) return null;
        } else {
            if (saved.learnIndex !== lesson.words.length - 1) return null;
            if (saved.stage === 'practice') {
                if (saved.reviewIndex !== 0 || saved.answers.length < saved.questionIndex ||
                        saved.answers.length > saved.questionIndex + 1) return null;
            } else {
                if (saved.answers.length !== lesson.questions.length ||
                        saved.questionIndex !== lesson.questions.length - 1) return null;
                var missed = missedWordIds(lesson, saved);
                if (saved.stage === 'review' && (!missed.length || saved.reviewIndex >= missed.length)) return null;
                if (saved.stage === 'results' && saved.reviewIndex !== Math.max(0, missed.length - 1)) return null;
            }
        }
        // Copy recognised fields only; stored browser data is not trusted.
        return {
            version: 1, lessonId: lesson.id, revision: lesson.revision,
            stage: saved.stage, learnIndex: saved.learnIndex,
            questionIndex: saved.questionIndex, answers: saved.answers.slice(),
            reviewIndex: saved.reviewIndex,
        };
    }

    function transition(lesson, current, action) {
        if (action.type === 'RESTART') return createState(lesson);
        var state = restoreState(lesson, current);
        if (!state) return createState(lesson);
        if (action.type === 'BACK' && state.stage === 'learn' && state.learnIndex > 0) {
            state.learnIndex--;
        } else if (action.type === 'ANSWER' && state.stage === 'practice') {
            var question = lesson.questions[state.questionIndex];
            if (state.answers.length === state.questionIndex && question.option_ids.indexOf(action.value) !== -1) {
                state.answers.push(action.value);
            }
        } else if (action.type === 'NEXT') {
            if (state.stage === 'learn') {
                if (state.learnIndex < lesson.words.length - 1) state.learnIndex++;
                else state.stage = 'practice';
            } else if (state.stage === 'practice' && state.answers.length > state.questionIndex) {
                if (state.questionIndex < lesson.questions.length - 1) state.questionIndex++;
                else state.stage = missedWordIds(lesson, state).length ? 'review' : 'results';
            } else if (state.stage === 'review') {
                if (state.reviewIndex < missedWordIds(lesson, state).length - 1) state.reviewIndex++;
                else state.stage = 'results';
            }
        }
        return state;
    }

    function storageKey(lesson) {
        return 'wordier.learn.v1.' + lesson.collection_id + '.' + lesson.id;
    }

    function loadProgress(lesson, getStorage) {
        var fresh = {state: createState(lesson), found: false, available: true, reset: false};
        var raw;
        try {
            raw = getStorage().getItem(storageKey(lesson));
        } catch (error) {
            fresh.available = false;
            return fresh;
        }
        if (raw === null) return fresh;
        var restored;
        try {
            restored = restoreState(lesson, JSON.parse(raw));
        } catch (error) {
            restored = null;
        }
        if (!restored) {
            fresh.reset = true;
            return fresh;
        }
        return {state: restored, found: true, available: true, reset: false};
    }

    function saveProgress(lesson, state, getStorage) {
        try {
            getStorage().setItem(storageKey(lesson), JSON.stringify(state));
            return true;
        } catch (error) {
            return false;
        }
    }

    function getCourseProgress(lessons, getStorage) {
        var entries = lessons.map(function (lesson) {
            return {lesson: lesson, progress: loadProgress(lesson, getStorage)};
        });
        var completed = entries.filter(function (entry) {
            return entry.progress.found && entry.progress.state.stage === 'results';
        }).length;
        var continuing = entries.find(function (entry) {
            return entry.progress.found && entry.progress.state.stage !== 'results';
        });
        var next = continuing || entries.find(function (entry) { return !entry.progress.found; });
        return {
            entries: entries,
            total: entries.length,
            completed: completed,
            available: entries.every(function (entry) { return entry.progress.available; }),
            nextLesson: next ? next.lesson : null,
            continuing: !!continuing,
        };
    }

    return {
        createState: createState, restoreState: restoreState, transition: transition,
        missedWordIds: missedWordIds, score: score, storageKey: storageKey,
        loadProgress: loadProgress, saveProgress: saveProgress,
        getCourseProgress: getCourseProgress,
    };
}));
