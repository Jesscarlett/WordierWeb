(function (root, factory) {
    if (typeof module === 'object' && module.exports) module.exports = factory(require('./lesson_state'), require('./set_review_state'), require('./review_state'));
    else root.WordierProgressBackup = factory(root.WordierLessons, root.WordierSetReview, root.WordierReview);
}(typeof window !== 'undefined' ? window : this, function (lessonEngine, mixedEngine, reviewEngine) {
    'use strict';
    var FORMAT = 'wordier-learn-progress', MAX_SIZE = 2 * 1024 * 1024;
    function plain(value) { return value && typeof value === 'object' && !Array.isArray(value); }
    function natural(value) { return Number.isSafeInteger(value) && value >= 0; }
    function fail(message) { throw new Error(message); }
    function specification(lessons) {
        if (!Array.isArray(lessons) || !lessons.length) fail('Choose a course with published lessons to manage its progress.');
        var specs = [], groups = {}, collectionId = lessons[0].collection_id;
        if (typeof collectionId !== 'string' || !collectionId || lessons.some(function (lesson) {
            return lesson.collection_id !== collectionId;
        })) fail('Back up or restore one course at a time.');
        lessons.forEach(function (lesson) {
            specs.push({key: reviewEngine.epochKey(lesson), type: 'epoch', lesson: lesson});
            specs.push({key: lessonEngine.storageKey(lesson), type: 'lesson', lesson: lesson});
            (groups[lesson.set_id] || (groups[lesson.set_id] = [])).push(lesson);
        });
        Object.keys(groups).forEach(function (id) {
            var set = {id: id, collection_id: collectionId};
            specs.push({key: mixedEngine.storageKey(set), type: 'mixed', set: set, lessons: groups[id]});
        });
        specs.push({key: reviewEngine.storageKey(collectionId), type: 'review'});
        return specs;
    }
    function readAll(specs, getStorage) {
        var snapshot = {};
        try { specs.forEach(function (spec) { snapshot[spec.key] = getStorage().getItem(spec.key); }); }
        catch (error) { fail('Saved progress cannot be read in this browser. Allow browser storage, then try again.'); }
        return snapshot;
    }
    function memory(values) { return function () { return {getItem: function (key) {
        return Object.prototype.hasOwnProperty.call(values, key) ? values[key] : null;
    }}; }; }
    function parse(encoded) {
        try { return JSON.parse(encoded); } catch (error) { fail('A saved progress record is not valid JSON.'); }
    }
    function normalise(lessons, values, strict) {
        var specs = specification(lessons), data = {}, warnings = [], summary = {
            records: 0, completedLessons: 0, inProgressLessons: 0, mixedSets: 0, activeMixedReviews: 0, trickyHistory: false,
        };
        specs.forEach(function (spec) {
            var encoded = values[spec.key];
            if (encoded === null || encoded === undefined) return;
            try {
                var value, loaded;
                if (typeof encoded !== 'string' || encoded.length > MAX_SIZE) fail('A progress record is too large or has the wrong format.');
                if (spec.type === 'epoch') {
                    if (!/^\d+$/.test(encoded) || !natural(Number(encoded))) fail('A lesson restart record is invalid.');
                    data[spec.key] = String(Number(encoded));
                } else if (spec.type === 'lesson') {
                    value = lessonEngine.restoreState(spec.lesson, parse(encoded));
                    if (!value) fail('A lesson record is invalid or belongs to a different lesson revision.');
                    data[spec.key] = JSON.stringify(value);
                    if (value.stage === 'results') summary.completedLessons++;
                    else summary.inProgressLessons++;
                } else if (spec.type === 'mixed') {
                    value = parse(encoded);
                    loaded = mixedEngine.load(spec.set, spec.lessons, memory(Object.assign({}, data, {[spec.key]: encoded})));
                    if (loaded.reset) fail('A mixed-review record is invalid or does not match the current lessons.');
                    if (value.mistakes !== undefined) {
                        if (!plain(value.mistakes) || !natural(value.mistakeSequence) ||
                                Object.keys(value.mistakes).length !== Object.keys(loaded.state.mistakes).length) fail('A mixed-review mistake record is invalid.');
                    }
                    data[spec.key] = JSON.stringify(loaded.state);
                    summary.mixedSets++;
                    if (loaded.state.session && !loaded.state.session.done) summary.activeMixedReviews++;
                } else {
                    value = parse(encoded);
                    if (!plain(value) || value.version !== 1 || !natural(value.sequence) || !plain(value.words)) fail('Tricky-word history has an unsupported format.');
                    loaded = reviewEngine.load(lessons, memory(Object.assign({}, data, {[spec.key]: encoded})));
                    if (Object.keys(value.words).length !== Object.keys(loaded.state.words).length) fail('Tricky-word history contains invalid records.');
                    if (loaded.reset) warnings.push('A saved tricky-word session is out of date. Its word history is included, but that session will start afresh.');
                    data[spec.key] = JSON.stringify(loaded.state); summary.trickyHistory = true;
                }
            } catch (error) {
                if (strict) fail(error.message);
                warnings.push('One invalid or out-of-date saved record could not be included.');
            }
        });
        summary.records = Object.keys(data).length;
        return {records: specs.filter(function (spec) { return Object.prototype.hasOwnProperty.call(data, spec.key); }).map(function (spec) {
            return {key: spec.key, value: data[spec.key]};
        }), summary: summary, warnings: warnings};
    }
    function capture(lessons, getStorage, now) {
        var snapshot = readAll(specification(lessons), getStorage);
        var result = normalise(lessons, snapshot, false);
        result.bundle = {format: FORMAT, version: 1, collectionId: lessons[0].collection_id,
            createdAt: (now || new Date()).toISOString(), records: result.records};
        return result;
    }
    function incoming(lessons, bundle) {
        var specs = specification(lessons), allowed = {}, values = {};
        specs.forEach(function (spec) { allowed[spec.key] = true; });
        if (!plain(bundle) || bundle.format !== FORMAT || bundle.version !== 1 || bundle.collectionId !== lessons[0].collection_id ||
                typeof bundle.createdAt !== 'string' || !Number.isFinite(Date.parse(bundle.createdAt))) fail('Choose a compatible Wordier progress backup for this course.');
        if (!Array.isArray(bundle.records) || !bundle.records.length || bundle.records.length > specs.length) fail('This backup has no saved progress or contains too many records.');
        bundle.records.forEach(function (record) {
            if (!plain(record) || typeof record.key !== 'string' || !Object.prototype.hasOwnProperty.call(allowed, record.key) ||
                    typeof record.value !== 'string' || Object.prototype.hasOwnProperty.call(values, record.key)) fail('This backup contains unsupported or duplicate records.');
            values[record.key] = record.value;
        });
        return normalise(lessons, values, true);
    }
    function prepare(lessons, encoded, getStorage) {
        if (typeof encoded !== 'string' || encoded.length > MAX_SIZE) fail('Choose a progress backup smaller than 2 MB.');
        var bundle;
        try { bundle = JSON.parse(encoded); } catch (error) { fail('This file is not a valid progress backup.'); }
        var result = incoming(lessons, bundle);
        var before = readAll(specification(lessons), getStorage);
        return {bundle: bundle, records: result.records, summary: result.summary, warnings: result.warnings,
            current: normalise(lessons, before, false).summary, before: before};
    }
    function restore(lessons, plan, getStorage) {
        var specs = specification(lessons), current, records;
        try {
            records = incoming(lessons, plan.bundle).records;
            current = readAll(specs, getStorage);
        } catch (error) { return {ok: false, message: error.message}; }
        if (!plan.before || !specs.every(function (spec) { return current[spec.key] === plan.before[spec.key]; })) {
            return {ok: false, changed: true, message: 'Learn progress changed while this preview was open. Choose the backup again to review the latest progress before restoring.'};
        }
        var target = {}, journal = [];
        records.forEach(function (record) { target[record.key] = record.value; });
        function apply(spec) {
            var value = Object.prototype.hasOwnProperty.call(target, spec.key) ? target[spec.key] : null;
            if (value === current[spec.key]) return;
            journal.push(spec.key);
            if (value === null) getStorage().removeItem(spec.key);
            else getStorage().setItem(spec.key, value);
        }
        try {
            // Store incoming records before removing old records. Never clear
            // browser storage or touch keys outside this collection's allowlist.
            specs.filter(function (spec) { return Object.prototype.hasOwnProperty.call(target, spec.key); }).forEach(apply);
            specs.filter(function (spec) { return !Object.prototype.hasOwnProperty.call(target, spec.key); }).forEach(apply);
            return {ok: true};
        } catch (error) {
            var rolledBack = true;
            journal.reverse().forEach(function (key) {
                try {
                    if (current[key] === null) getStorage().removeItem(key);
                    else getStorage().setItem(key, current[key]);
                } catch (rollbackError) { rolledBack = false; }
            });
            return {ok: false, rolledBack: rolledBack, message: rolledBack ?
                'The backup could not be restored. Your previous Learn progress was put back. Check browser storage and try again.' :
                'The restore stopped and some changes may remain. Keep your backup file and try again when browser storage is available.'};
        }
    }
    return {MAX_SIZE: MAX_SIZE, capture: capture, prepare: prepare, restore: restore};
}));
