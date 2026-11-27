(function () {
  'use strict';

  var storageKey = 'loanlens-theme';
  var root = document.documentElement;
  function applyTheme(theme) {
    root.dataset.theme = theme === 'dark' ? 'dark' : 'light';
    var toggle = document.getElementById('theme-toggle');
    if (toggle) toggle.setAttribute('aria-checked', String(root.dataset.theme === 'dark'));
  }

  // Apply before the stylesheet paints, including when returning to saved pages.
  var savedTheme;
  try { savedTheme = window.localStorage.getItem(storageKey); } catch (error) { /* Storage may be disabled. */ }
  applyTheme(savedTheme);

  function initializeMenu() {
    var profile = document.getElementById('profile-toggle');
    var panel = document.getElementById('profile-preferences');
    var toggle = document.getElementById('theme-toggle');
    if (!profile || !panel || !toggle) return;
    applyTheme(root.dataset.theme);

    function closeMenu() {
      panel.hidden = true;
      profile.setAttribute('aria-expanded', 'false');
    }
    profile.addEventListener('click', function () {
      panel.hidden = !panel.hidden;
      profile.setAttribute('aria-expanded', String(!panel.hidden));
    });
    toggle.addEventListener('click', function () {
      var next = root.dataset.theme === 'dark' ? 'light' : 'dark';
      applyTheme(next);
      try { window.localStorage.setItem(storageKey, next); } catch (error) { /* The current page still switches. */ }
    });
    document.addEventListener('click', function (event) {
      if (!profile.parentElement.contains(event.target)) closeMenu();
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && !panel.hidden) {
        closeMenu();
        profile.focus();
      }
    });
    profile.parentElement.addEventListener('focusout', function (event) {
      if (!profile.parentElement.contains(event.relatedTarget)) closeMenu();
    });
    panel.querySelector('a').addEventListener('click', closeMenu);
  }

  window.addEventListener('storage', function (event) {
    if (event.key === storageKey || event.key === null) applyTheme(event.newValue);
  });
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initializeMenu);
  } else {
    initializeMenu();
  }
}());
