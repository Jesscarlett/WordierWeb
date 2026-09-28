(function () {
  'use strict';

  const tools = document.querySelector('[data-bookshop-tools]');
  if (!tools) return;

  const search = document.getElementById('bookshop-search');
  const buttons = Array.from(tools.querySelectorAll('[data-category]'));
  const cards = Array.from(document.querySelectorAll('[data-book-card]'));
  const count = document.querySelector('[data-result-count]');
  const empty = document.querySelector('[data-empty-state]');
  const reset = document.querySelector('[data-reset-filters]');

  let category = 'all';

  const normalise = value =>
    value
      .toLowerCase()
      .normalize('NFKD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/[’']/g, '')
      .replace(/[^a-z0-9]+/g, ' ')
      .trim();

  const searchable = cards.map(card =>
    normalise(card.dataset.search)
  );

  function filterStories() {
    const words = normalise(search.value)
      .split(/\s+/)
      .filter(Boolean);

    let visible = 0;

    cards.forEach((card, index) => {
      const matches =
        (category === 'all' || card.dataset.collection === category) &&
        words.every(word => searchable[index].includes(word));

      card.hidden = !matches;

      if (matches) visible += 1;
    });

    buttons.forEach(button =>
      button.setAttribute(
        'aria-pressed',
        String(button.dataset.category === category)
      )
    );

    count.textContent =
      visible === cards.length
        ? `Showing all ${visible} stories`
        : `Showing ${visible} of ${cards.length} stories`;

    empty.hidden = visible !== 0;
  }

  buttons.forEach(button =>
    button.addEventListener('click', () => {
      category = button.dataset.category;
      filterStories();
    })
  );

  search.addEventListener('input', filterStories);

  reset.addEventListener('click', () => {
    category = 'all';
    search.value = '';
    filterStories();
    search.focus();
  });

  tools.hidden = false;
  filterStories();
}());