(() => {
  const figures = Array.from(document.querySelectorAll('.post-body figure'));
  if (!figures.length) return;

  // Group figures: figures inside the same .gallery share a group;
  // standalone figures are their own group of 1.
  const groups = new Map();
  for (const fig of figures) {
    const key = fig.closest('.gallery') || fig;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(fig);
  }

  let overlay = null;
  let currentGroup = null;
  let currentIndex = 0;

  function buildOverlay() {
    overlay = document.createElement('div');
    overlay.className = 'lightbox';
    overlay.innerHTML =
      '<button class="lightbox-close" aria-label="Close">×</button>' +
      '<button class="lightbox-prev" aria-label="Previous">‹</button>' +
      '<button class="lightbox-next" aria-label="Next">›</button>' +
      '<img alt="">' +
      '<figcaption></figcaption>';
    document.body.appendChild(overlay);

    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) close();
    });
    overlay.querySelector('.lightbox-close').addEventListener('click', close);
    overlay.querySelector('.lightbox-prev').addEventListener('click', () => navigate(-1));
    overlay.querySelector('.lightbox-next').addEventListener('click', () => navigate(1));
  }

  function open(group, index) {
    if (!overlay) buildOverlay();
    currentGroup = group;
    currentIndex = index;
    render();
    overlay.style.display = 'flex';
    requestAnimationFrame(() => overlay.classList.add('is-open'));
    document.removeEventListener('keydown', onKey);
    document.addEventListener('keydown', onKey);
  }

  function close() {
    if (!overlay) return;
    overlay.classList.remove('is-open');
    overlay.addEventListener('transitionend', hideOnce, { once: true });
    setTimeout(hideOnce, 250);
    document.removeEventListener('keydown', onKey);
  }

  function hideOnce() {
    if (!overlay || overlay.classList.contains('is-open')) return;
    overlay.style.display = 'none';
  }

  function navigate(delta) {
    if (!currentGroup || currentGroup.length <= 1) return;
    currentIndex = (currentIndex + delta + currentGroup.length) % currentGroup.length;
    render();
  }

  function render() {
    const fig = currentGroup[currentIndex];
    const sourceImg = fig.querySelector('img');
    const sourceCap = fig.querySelector('figcaption');
    const ovImg = overlay.querySelector('img');
    const ovCap = overlay.querySelector('figcaption');

    ovImg.src = sourceImg.src;
    ovImg.alt = sourceImg.alt || '';
    if (sourceCap && sourceCap.textContent.trim()) {
      ovCap.textContent = sourceCap.textContent;
      ovCap.style.display = '';
    } else {
      ovCap.textContent = '';
      ovCap.style.display = 'none';
    }
    const single = currentGroup.length <= 1;
    overlay.querySelector('.lightbox-prev').style.display = single ? 'none' : '';
    overlay.querySelector('.lightbox-next').style.display = single ? 'none' : '';
  }

  function onKey(e) {
    if (e.key === 'Escape') close();
    else if (e.key === 'ArrowLeft') navigate(-1);
    else if (e.key === 'ArrowRight') navigate(1);
  }

  for (const [, group] of groups) {
    group.forEach((fig, idx) => {
      fig.addEventListener('click', () => open(group, idx));
    });
  }
})();
