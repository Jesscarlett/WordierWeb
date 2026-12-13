(function () {
    'use strict';
    var lessons = JSON.parse(document.getElementById('progress-lessons-data').textContent);
    var engine = window.WordierProgressBackup, plan = null, generation = 0;
    var getStorage = function () { return window.localStorage; };
    function element(id) { return document.getElementById(id); }
    function text(id, value) { element(id).textContent = value; }
    function message(value, focus) {
        text('progress-message', value); element('progress-message').hidden = !value;
        if (focus) element('progress-message').focus();
    }
    function summary(value) {
        return value.completedLessons + ' completed ' + (value.completedLessons === 1 ? 'lesson' : 'lessons') + ', ' +
            value.inProgressLessons + (value.inProgressLessons === 1 ? ' lesson' : ' lessons') + ' in progress, ' +
            value.mixedSets + (value.mixedSets === 1 ? ' set' : ' sets') + ' with mixed-review progress' +
            (value.trickyHistory ? ', and tricky-word history.' : '.');
    }
    function refresh() {
        try {
            var current = engine.capture(lessons, getStorage);
            text('progress-current', summary(current.summary));
            element('progress-download').disabled = current.summary.records === 0;
            element('progress-download-current').disabled = current.summary.records === 0;
        } catch (error) {
            element('progress-download').disabled = true; element('progress-download-current').disabled = true;
            text('progress-current', 'Saved progress is unavailable in this browser.'); message(error.message);
        }
    }
    function download() {
        try {
            var current = engine.capture(lessons, getStorage);
            if (!current.summary.records) { message('There is no saved Learn progress to back up yet.', true); return; }
            var file = new Blob([JSON.stringify(current.bundle, null, 2)], {type: 'application/json'});
            var url = window.URL.createObjectURL(file), link = document.createElement('a');
            var date = new Date(current.bundle.createdAt);
            var day = date.getFullYear() + '-' + String(date.getMonth() + 1).padStart(2, '0') + '-' + String(date.getDate()).padStart(2, '0');
            link.href = url; link.download = 'wordier-' + current.bundle.collectionId + '-progress-' + day + '.json';
            document.body.appendChild(link); link.click(); document.body.removeChild(link);
            window.setTimeout(function () { window.URL.revokeObjectURL(url); }, 1000);
            message('Progress backup downloaded.' + (current.warnings.length ? ' ' + current.warnings.join(' ') : ''), true);
        } catch (error) { message('The backup could not be downloaded. ' + error.message, true); }
    }
    function cancel() {
        generation++; plan = null; element('progress-file').value = '';
        element('progress-preview').hidden = true; element('progress-confirm').checked = false;
        element('progress-restore').disabled = true;
    }
    element('progress-file').addEventListener('change', function () {
        var request = ++generation; plan = null;
        element('progress-preview').hidden = true; element('progress-confirm').checked = false;
        element('progress-restore').disabled = true; message('');
        var file = element('progress-file').files[0];
        if (!file) return;
        if (file.size > engine.MAX_SIZE) { message('Choose a progress backup smaller than 2 MB.', true); return; }
        var reader = new FileReader();
        reader.onload = function () {
            if (request !== generation) return;
            try {
                plan = engine.prepare(lessons, reader.result, getStorage);
                text('progress-backup-date', 'Backup created: ' + new Date(plan.bundle.createdAt).toLocaleString());
                text('progress-incoming', 'In this backup: ' + summary(plan.summary));
                text('progress-existing', 'Currently in this browser: ' + summary(plan.current));
                text('progress-import-notes', plan.warnings.join(' '));
                element('progress-import-notes').hidden = !plan.warnings.length;
                element('progress-preview').hidden = false; element('progress-preview-heading').focus();
            } catch (error) { message(error.message, true); }
        };
        reader.onerror = function () { if (request === generation) message('The selected file could not be read. Choose the backup again.', true); };
        reader.readAsText(file);
    });
    element('progress-confirm').addEventListener('change', function () {
        element('progress-restore').disabled = !plan || !element('progress-confirm').checked;
    });
    element('progress-restore').addEventListener('click', function () {
        if (!plan || !element('progress-confirm').checked) return;
        var result = engine.restore(lessons, plan, getStorage);
        cancel(); refresh(); message(result.ok ? 'Your Learn progress has been restored. You can return to your lessons.' : result.message, true);
    });
    element('progress-download').addEventListener('click', download);
    element('progress-download-current').addEventListener('click', download);
    element('progress-cancel').addEventListener('click', function () { cancel(); message('Restore cancelled. Saved progress has not changed.'); });
    window.addEventListener('pageshow', refresh); window.addEventListener('storage', refresh);
    refresh();
}());
