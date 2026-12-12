(() => {
  // The course homepage is a standalone document outside the book's client router.
  const courseHome = new URL('./', document.currentScript.src);
  document.addEventListener('click', event => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey
        || event.altKey || event.shiftKey) return;
    const link = event.target.closest('a[href]');
    if (!link || (link.target && link.target !== '_self')) return;
    const target = new URL(link.href);
    if (target.origin !== courseHome.origin || target.pathname !== courseHome.pathname) return;
    event.preventDefault();
    location.assign(target);
  }, {capture: true});

  const sidebarSelector = '.myst-primary-sidebar-toc';
  const labelSelector = `${sidebarSelector} :is(a.myst-toc-item, .myst-toc-item > :is(a, div)[title])`;
  const tooltip = document.createElement('div');
  tooltip.className = 'course-toc-tooltip';
  tooltip.setAttribute('aria-hidden', 'true');
  tooltip.hidden = true;

  let activeLabel;
  let originalTitle;
  let hideTimer;

  function hideTooltip() {
    clearTimeout(hideTimer);
    if (!activeLabel) return;

    if (originalTitle === null) activeLabel.removeAttribute('title');
    else activeLabel.setAttribute('title', originalTitle);
    activeLabel = null;
    tooltip.hidden = true;
  }

  function positionTooltip(label) {
    const gap = 8;
    const sidebar = label.closest(sidebarSelector).getBoundingClientRect();
    const anchor = label.getBoundingClientRect();
    const viewportWidth = document.documentElement.clientWidth;
    const rightSpace = viewportWidth - sidebar.right - 2 * gap;
    const besideSidebar = rightSpace >= 240;

    tooltip.style.maxWidth = besideSidebar ? `min(28rem, ${rightSpace}px)` : '';
    const left = besideSidebar ? sidebar.right + gap : anchor.left;
    let top = besideSidebar ? anchor.top : anchor.bottom + gap;
    const bottomLimit = window.innerHeight - tooltip.offsetHeight - gap;
    if (!besideSidebar && top > bottomLimit) top = anchor.top - tooltip.offsetHeight - gap;

    tooltip.style.left = `${Math.max(gap, Math.min(left, viewportWidth - tooltip.offsetWidth - gap))}px`;
    tooltip.style.top = `${Math.max(gap, Math.min(top, bottomLimit))}px`;
  }

  function showTooltip(label) {
    clearTimeout(hideTimer);
    if (label === activeLabel) return;
    hideTooltip();
    if (!label || label.scrollWidth <= label.clientWidth) return;

    activeLabel = label;
    originalTitle = label.getAttribute('title');
    tooltip.textContent = originalTitle || label.textContent.trim();
    label.title = '';
    if (!tooltip.isConnected) document.body.append(tooltip);
    tooltip.hidden = false;
    positionTooltip(label);
  }

  document.addEventListener('pointerover', event => {
    if (event.pointerType === 'touch') return;
    const label = event.target.closest(labelSelector);
    if (label) showTooltip(label);
  });
  document.addEventListener('pointerout', event => {
    if (activeLabel?.contains(event.target) && !activeLabel.contains(event.relatedTarget)) {
      hideTimer = setTimeout(hideTooltip, 160);
    }
  });
  tooltip.addEventListener('pointerenter', () => clearTimeout(hideTimer));
  tooltip.addEventListener('pointerleave', hideTooltip);

  document.addEventListener('focusin', event => {
    if (event.target.matches(':focus-visible')) showTooltip(event.target.closest(labelSelector));
  });
  document.addEventListener('focusout', event => {
    if (event.target === activeLabel) hideTooltip();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') hideTooltip();
  });
  document.addEventListener('click', hideTooltip, {capture: true});
  document.addEventListener('scroll', hideTooltip, {capture: true, passive: true});
  window.addEventListener('resize', hideTooltip);
})();
