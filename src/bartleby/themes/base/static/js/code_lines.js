// ABOUTME: Selects a code line or a range from the URL hash and on a line-number click.
// ABOUTME: Shared across both themes; the themes skin the selection, this only drives it.

(function () {
  // The one class the script owns on a line span, plus aria-current so assistive technology
  // hears the line as selected (the themes carry the visible tint, a bold number, and a
  // gutter marker glyph). Nothing else on the element is touched.
  var SELECTED_CLASS = 'is-selected';
  // A code-line hash is #__codelineno-BLOCK-LINE, optionally a range -BLOCK-LINE:END. Any
  // other anchor (a heading id, say) does not match, so this script leaves it to the browser.
  var HASH_RE = /^#__codelineno-(\d+)-(\d+)(?::(\d+))?$/;

  document.addEventListener('DOMContentLoaded', function () {
    var main = document.getElementById('main-content');
    if (main === null) {
      return;
    }

    // The line the next shift-click extends from: the last line selected by a plain click or
    // a single-line hash. Null until the reader selects one.
    var anchorBlock = null;
    var anchorLine = null;

    function lineSpan(block, line) {
      // The clickable number links to #__codelineno-B-N; the matching id sits on the inert
      // anchor inside the line span, so the span is that anchor's nearest id="__span-" parent.
      var target = document.getElementById('__codelineno-' + block + '-' + line);
      return target === null ? null : target.closest('[id^="__span-"]');
    }

    function clearSelection() {
      var selected = main.querySelectorAll('.' + SELECTED_CLASS);
      for (var index = 0; index < selected.length; index += 1) {
        selected[index].classList.remove(SELECTED_CLASS);
        selected[index].removeAttribute('aria-current');
      }
    }

    function applySelection(block, start, end) {
      // A reversed range reads the same as a forward one; a range that runs past the block's
      // last line stops at the gap, since the ids are contiguous from the block's first line.
      var low = Math.min(start, end);
      var high = Math.max(start, end);
      var first = null;
      for (var line = low; line <= high; line += 1) {
        var span = lineSpan(block, line);
        if (span === null) {
          break;
        }
        span.classList.add(SELECTED_CLASS);
        span.setAttribute('aria-current', 'true');
        if (first === null) {
          first = span;
        }
      }
      return first;
    }

    function selectFromHash() {
      var match = HASH_RE.exec(window.location.hash);
      clearSelection();
      if (match === null) {
        return null;
      }
      var block = match[1];
      var start = parseInt(match[2], 10);
      var end = match[3] === undefined ? start : parseInt(match[3], 10);
      anchorBlock = block;
      anchorLine = start;
      return applySelection(block, start, end);
    }

    function scrollTo(span) {
      if (span === null) {
        return;
      }
      // Reduced motion gets an instant jump; the themes' html scroll-padding-top, which
      // scrollIntoView honors, keeps the selected line clear of the sticky header.
      var reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      span.scrollIntoView({ block: 'start', behavior: reduced ? 'auto' : 'smooth' });
    }

    function writeHash(block, start, end) {
      var hash = '#__codelineno-' + block + '-' + start;
      if (end !== start) {
        hash += ':' + end;
      }
      // replaceState keeps the shareable URL current without a history entry per click and
      // without firing hashchange, so the selection is not applied twice.
      window.history.replaceState(null, '', hash);
    }

    main.addEventListener('click', function (event) {
      // A modifier click other than Shift (Ctrl or Cmd to open a tab, for one) is the
      // browser's to handle, so it is left alone.
      if (event.ctrlKey || event.metaKey || event.altKey) {
        return;
      }
      // A Mermaid diagram (pre.mermaid) is not a code block, so a link drawn inside one is
      // the diagram's own and never a line number.
      var link = event.target.closest('a[href^="#__codelineno-"]');
      if (link === null || !main.contains(link) || link.closest('pre.mermaid') !== null) {
        return;
      }
      var match = HASH_RE.exec(link.getAttribute('href') || '');
      if (match === null) {
        return;
      }
      event.preventDefault();
      var block = match[1];
      var line = parseInt(match[2], 10);
      // Shift extends from the anchor line, but only within one block and only when an anchor
      // exists; otherwise the click starts a fresh single-line selection.
      var extending = event.shiftKey && anchorBlock === block && anchorLine !== null;
      var start = extending ? anchorLine : line;
      var end = line;
      clearSelection();
      applySelection(block, start, end);
      writeHash(block, start, end);
      if (!extending) {
        anchorBlock = block;
        anchorLine = line;
      }
    });

    // The Back button and any in-page jump to a code-line hash reselect the line; a jump to a
    // heading leaves the HASH_RE unmatched, so the old selection clears and nothing new is set.
    window.addEventListener('hashchange', function () {
      scrollTo(selectFromHash());
    });

    scrollTo(selectFromHash());
  });
})();
