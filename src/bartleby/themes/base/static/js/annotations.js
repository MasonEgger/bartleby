// ABOUTME: Opens a markwright annotation's note in a popover beside its numbered marker.
// ABOUTME: Shared across both themes; without it each marker stays a plain link to its list item.

(function () {
  // The first popover's id; a nested note's popover adds its depth (bartleby-annotation-2).
  var POPOVER_ID = 'bartleby-annotation';
  // The class on the root element that tells the theme CSS the script runs, so the
  // ol.mw-annotations lists hide on screen. Print and a page without JavaScript keep them.
  var READY_CLASS = 'js-annotations';
  var OPEN_CLASS = 'is-open';
  var MARKER_SELECTOR = 'a.mw-annotation';

  // The shared positioner from floating.js, which base.html loads before this script.
  var positionFloating = window.bartlebyPositionFloating;

  function noteFor(marker) {
    var href = marker.getAttribute('href') || '';
    return href.charAt(0) === '#' ? document.getElementById(href.slice(1)) : null;
  }

  function prepareMarker(marker) {
    marker.setAttribute('aria-expanded', 'false');
    marker.setAttribute('aria-label', 'Annotation ' + marker.textContent.trim());
  }

  document.addEventListener('DOMContentLoaded', function () {
    var main = document.getElementById('main-content');
    if (main === null) {
      return;
    }
    var markers = Array.prototype.filter.call(
      main.querySelectorAll(MARKER_SELECTOR),
      function (marker) {
        return noteFor(marker) !== null;
      }
    );
    if (markers.length === 0) {
      return;
    }
    markers.forEach(prepareMarker);
    document.documentElement.classList.add(READY_CLASS);

    // The open notes, outermost first. A marker inside an open note opens its own note
    // one level up, which is how a nested annotation reads.
    var stack = [];

    function depthHolding(node) {
      for (var depth = stack.length - 1; depth >= 0; depth -= 1) {
        if (stack[depth].popover.contains(node) || stack[depth].marker.contains(node)) {
          return depth + 1;
        }
      }
      return 0;
    }

    function closeFrom(depth) {
      while (stack.length > depth) {
        var entry = stack.pop();
        entry.marker.setAttribute('aria-expanded', 'false');
        entry.marker.removeAttribute('aria-controls');
        entry.marker.classList.remove(OPEN_CLASS);
        entry.popover.remove();
      }
    }

    function open(marker, depth) {
      closeFrom(depth);
      var popover = document.createElement('div');
      popover.id = depth === 0 ? POPOVER_ID : POPOVER_ID + '-' + (depth + 1);
      popover.className = 'annotation-popover';
      // A copy of the note without its ids, so no id is on the page twice; a nested
      // marker in the copy still links to its note in the hidden list.
      popover.innerHTML = noteFor(marker).innerHTML;
      popover.querySelectorAll('[id]').forEach(function (node) {
        node.removeAttribute('id');
      });
      popover.querySelectorAll(MARKER_SELECTOR).forEach(prepareMarker);
      // The popover follows the annotated block in the document, so Tab moves from the
      // marker into a link inside the note. It is position: fixed, so it still floats
      // beside the marker wherever it sits in the tree.
      var block = marker.closest('.mw-annotated') || marker;
      block.parentNode.insertBefore(popover, block.nextSibling);
      positionFloating(marker, popover);
      marker.setAttribute('aria-controls', popover.id);
      marker.setAttribute('aria-expanded', 'true');
      marker.classList.add(OPEN_CLASS);
      stack.push({ marker: marker, popover: popover });
    }

    // A click, a tap, or Enter on a marker toggles its note; the link no longer jumps to
    // the hidden list.
    main.addEventListener('click', function (event) {
      var marker = event.target.closest ? event.target.closest(MARKER_SELECTOR) : null;
      if (marker === null || noteFor(marker) === null) {
        return;
      }
      event.preventDefault();
      var host = marker.closest('.annotation-popover');
      var depth = host === null ? 0 : depthHolding(host);
      if (stack[depth] && stack[depth].marker === marker) {
        closeFrom(depth);
      } else {
        open(marker, depth);
      }
    });

    // Escape closes the top note and returns focus to its marker.
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && stack.length > 0) {
        var marker = stack[stack.length - 1].marker;
        closeFrom(stack.length - 1);
        marker.focus();
      }
    });

    // A press closes every note the press is outside of.
    document.addEventListener('pointerdown', function (event) {
      if (stack.length > 0) {
        closeFrom(depthHolding(event.target));
      }
    });

    function follow() {
      stack.forEach(function (entry) {
        positionFloating(entry.marker, entry.popover);
      });
    }
    window.addEventListener('scroll', follow, { passive: true });
    window.addEventListener('resize', follow);
  });
})();
