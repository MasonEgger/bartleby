// ABOUTME: Opens a markwright a.mw-lightbox image in the dialog from partials/lightbox.html.
// ABOUTME: A modified click keeps the link's own behavior; with no script the link opens the image file.

(function () {
  var dialog = document.querySelector('dialog.lightbox');
  if (dialog === null || typeof dialog.showModal !== 'function') {
    return;
  }
  var image = dialog.querySelector('.lightbox-image');
  var closeButton = dialog.querySelector('.lightbox-close');
  // The link that opened the dialog, focused again on close so a keyboard reader lands where
  // they were even in a browser that does not focus a clicked link.
  var opener = null;

  document.addEventListener('click', function (event) {
    if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
        event.shiftKey || event.altKey) {
      return;
    }
    var link = event.target.closest('a.mw-lightbox');
    if (link === null) {
      return;
    }
    event.preventDefault();
    var thumbnail = link.querySelector('img');
    image.src = link.href;
    image.alt = thumbnail === null ? '' : thumbnail.alt;
    opener = link;
    dialog.showModal();
  });

  closeButton.addEventListener('click', function () {
    dialog.close();
  });

  // The dialog box has no padding of its own, so a click whose target is the dialog itself
  // landed on the backdrop.
  dialog.addEventListener('click', function (event) {
    if (event.target === dialog) {
      dialog.close();
    }
  });

  dialog.addEventListener('close', function () {
    image.removeAttribute('src');
    image.alt = '';
    if (opener !== null) {
      opener.focus();
      opener = null;
    }
  });
})();
