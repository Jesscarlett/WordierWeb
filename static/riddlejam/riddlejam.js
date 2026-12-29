(() => {
  const nav = document.querySelector('.rj-nav');
  const toggle = nav.querySelector('.rj-toggle');
  const menuOpen = () => toggle.getAttribute('aria-expanded') === 'true';
  const closeMenu = () => toggle.setAttribute('aria-expanded', 'false');

  toggle.addEventListener('click', () => toggle.setAttribute('aria-expanded', String(!menuOpen())));
  document.addEventListener('click', event => {
    if (!toggle.contains(event.target)) closeMenu();
  });
  nav.addEventListener('focusout', event => {
    if (!nav.contains(event.relatedTarget)) closeMenu();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && menuOpen()) {
      closeMenu();
      toggle.focus();
    }
  });
  window.matchMedia('(min-width: 900px)').addEventListener('change', closeMenu);

  const answers = document.querySelectorAll('.rj-answers button');
  const feedback = document.querySelector('.rj-feedback');
  const actions = document.querySelector('.rj-quiz .rj-actions');
  const { answer, hint, success } = feedback.dataset;

  answers.forEach(button => {
    button.addEventListener('click', () => {
      if (!actions.hidden) return;
      if (button.value !== answer) {
        button.classList.add('rj-miss');
        feedback.textContent = hint;
        return;
      }
      button.classList.add('rj-hit');
      // Keep the focused answer in the tab order while revealing the next actions.
      answers.forEach(choice => choice.setAttribute('aria-disabled', 'true'));
      feedback.textContent = success;
      actions.hidden = false;
    });
  });

  actions.querySelector('button').addEventListener('click', () => {
    answers.forEach(button => {
      button.classList.remove('rj-hit', 'rj-miss');
      button.removeAttribute('aria-disabled');
    });
    feedback.textContent = '';
    actions.hidden = true;
    answers[0].focus();
  });

  const track = document.querySelector('.rj-stories');
  const cards = track.children;
  const [previous, next] = document.querySelectorAll('.rj-controls button');
  const position = document.querySelector('.rj-controls [role="status"]');
  let first = 0;
  let last = 0;
  let stride = 0;

  function updateGallery() {
    stride = cards[1].offsetLeft - cards[0].offsetLeft;
    const visible = Math.round(track.clientWidth / stride);
    last = cards.length - visible;
    first = Math.min(last, Math.max(0, Math.round(track.scrollLeft / stride)));
    const range = visible === 1 ? String(first + 1) : `${first + 1}–${first + visible}`;
    const label = `${range} of ${cards.length}`;
    if (position.textContent !== label) position.textContent = label;

    const focused = document.activeElement;
    previous.disabled = first === 0;
    next.disabled = first === last;
    if (previous.disabled && focused === previous) next.focus({ preventScroll: true });
    if (next.disabled && focused === next) previous.focus({ preventScroll: true });
  }

  function goTo(index) {
    first = Math.max(0, Math.min(index, last));
    track.scrollTo({ left: first * stride });
  }

  previous.addEventListener('click', () => goTo(first - 1));
  next.addEventListener('click', () => goTo(first + 1));
  track.addEventListener('keydown', event => {
    const destinations = { ArrowLeft: first - 1, ArrowRight: first + 1, Home: 0, End: last };
    if (destinations[event.key] === undefined) return;
    event.preventDefault();
    goTo(destinations[event.key]);
  });
  // Keep quick consecutive presses relative to the requested card until snapping finishes.
  if ('onscrollend' in track) {
    track.addEventListener('scrollend', updateGallery);
  } else {
    let settled;
    track.addEventListener('scroll', () => {
      clearTimeout(settled);
      settled = setTimeout(updateGallery, 100);
    }, { passive: true });
  }
  new ResizeObserver(updateGallery).observe(track);
  updateGallery();
})();
