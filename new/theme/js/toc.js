(function () {
  const headings = document.querySelectorAll('.post-body h1, .post-body h2');
  const toc = document.getElementById('toc');
  if (!toc || headings.length < 2) return;

  const root = document.createElement('ol');
  let currentH2List = null;
  const linkById = {};
  const order = [];

  headings.forEach((h) => {
    if (!h.id) return;
    const li = document.createElement('li');
    const a = document.createElement('a');
    a.href = '#' + h.id;
    a.textContent = h.textContent;
    li.appendChild(a);
    linkById[h.id] = a;
    order.push(h.id);

    if (h.tagName === 'H1') {
      li.className = 'is-h1';
      root.appendChild(li);
      currentH2List = document.createElement('ol');
      li.appendChild(currentH2List);
    } else {
      li.className = 'is-h2';
      (currentH2List || root).appendChild(li);
    }
  });

  if (!root.children.length) return;
  toc.appendChild(root);

  let activeId = null;
  const setActive = (id) => {
    if (id === activeId) return;
    if (activeId && linkById[activeId]) linkById[activeId].classList.remove('is-active');
    activeId = id;
    if (linkById[activeId]) {
      linkById[activeId].classList.add('is-active');
      const idx = order.indexOf(activeId);
      order.forEach((oid, i) => {
        const a = linkById[oid];
        if (!a) return;
        if (i < idx) a.classList.add('is-visited');
        else a.classList.remove('is-visited');
      });
    }
  };

  const visible = new Set();
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) visible.add(e.target.id);
        else visible.delete(e.target.id);
      });
      if (visible.size) {
        const top = order.find((id) => visible.has(id));
        if (top) setActive(top);
      } else {
        // No heading currently in the activation band — keep the last one
        // visited above the band as active.
        let lastAbove = null;
        headings.forEach((h) => {
          if (h.getBoundingClientRect().top < window.innerHeight * 0.3) lastAbove = h.id;
        });
        if (lastAbove) setActive(lastAbove);
      }
    },
    { rootMargin: '-10% 0px -70% 0px', threshold: 0 }
  );

  headings.forEach((h) => observer.observe(h));
})();
