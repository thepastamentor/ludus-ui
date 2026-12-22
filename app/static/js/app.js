// Ludus UI — client behaviour (kept external so CSP can drop 'unsafe-inline').

// Auto-dismiss flash messages.
document.addEventListener('DOMContentLoaded', function () {
  setTimeout(function () {
    document.querySelectorAll('.flash').forEach(function (el) { el.remove(); });
  }, 6000);
});

// Confirmation dialogs for any form carrying a data-confirm attribute.
// Works for both native and HTMX submissions.
document.addEventListener('submit', function (e) {
  var form = e.target.closest ? e.target.closest('form[data-confirm]') : null;
  if (form) {
    var msg = form.getAttribute('data-confirm') || 'Are you sure?';
    if (!window.confirm(msg)) {
      e.preventDefault();
      e.stopPropagation();
      return false;
    }
  }
}, true);

// Keep live-log panels scrolled to the bottom after each HTMX swap.
document.addEventListener('htmx:afterSwap', function () {
  var panel = document.querySelector('[data-logscroll]');
  if (panel) { panel.scrollTop = panel.scrollHeight; }
});

// "Import config file" on the range config editor: read the chosen file into
// the YAML textarea without a page reload.
document.addEventListener('change', function (e) {
  var input = e.target.closest ? e.target.closest('[data-load-into]') : null;
  if (!input || !input.files || !input.files.length) return;
  var targetId = input.getAttribute('data-load-into');
  var textarea = document.getElementById(targetId);
  if (!textarea) return;
  var reader = new FileReader();
  reader.onload = function () { textarea.value = reader.result; };
  reader.readAsText(input.files[0]);
});