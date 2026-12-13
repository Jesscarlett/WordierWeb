(function () {
    'use strict';
    var search = document.getElementById('lesson-search');
    var filter = document.getElementById('lesson-set-filter');
    var status = document.getElementById('lesson-search-status');
    var groups = Array.prototype.slice.call(document.querySelectorAll('[data-set-id]'));

    function update() {
        var query = search.value.trim().toLowerCase();
        var numbered = /^(?:lesson\s*)?#?\s*(\d+)$/i.exec(query);
        var terms = query.split(/\s+/).filter(Boolean);
        var total = 0;
        groups.forEach(function (group) {
            var matches = 0;
            group.querySelectorAll('[data-lesson-card]').forEach(function (card) {
                var haystack = card.dataset.search.toLowerCase();
                var matchesSearch = numbered ? haystack.split(/\s+/)[0] === String(Number(numbered[1])) :
                    terms.every(function (term) { return haystack.indexOf(term) !== -1; });
                var visible = (!filter.value || filter.value === group.dataset.setId) && matchesSearch;
                card.hidden = !visible;
                if (visible) matches++;
            });
            group.hidden = matches === 0;
            if (matches && (terms.length || filter.value)) group.open = true;
            total += matches;
        });
        status.textContent = total ? total + (total === 1 ? ' lesson found.' : ' lessons found.') :
            'No lessons found. Try another word or choose All sets.';
    }

    function openLinkedSet() {
        var id;
        try { id = decodeURIComponent(window.location.hash.slice(1)); } catch (error) { return; }
        var group = groups.find(function (candidate) { return candidate.id === id; });
        if (!group && id !== 'lesson-list') return;
        search.value = '';
        filter.value = '';
        update();
        if (group) group.open = true;
    }

    search.addEventListener('input', update);
    filter.addEventListener('change', update);
    window.addEventListener('hashchange', openLinkedSet);
    window.addEventListener('pageshow', function () {
        update();
        if (!search.value.trim() && !filter.value) openLinkedSet();
    });
    openLinkedSet();
}());
