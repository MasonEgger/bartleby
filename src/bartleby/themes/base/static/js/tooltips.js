// ABOUTME: Shows one styled tooltip for an abbreviation, a titled link, or a footnote on a page.
// ABOUTME: Shared across both themes; hover and focus open it, Escape closes it (WCAG 1.4.13).

(function () {
  // The one attribute the script owns: the native title is parked here while the tooltip is
  // shown, so the browser draws no second tooltip. It is script-private, never an author's,
  // so moving it never touches an author's own data-title (attr_list can set one).
  var STASH_ATTR = 'data-bartleby-title';
  // A valid trigger lives inside the page body. While the tooltip is shown the native title
  // is parked in STASH_ATTR, so the stashed variants are matched too; an open trigger
  // therefore still resolves, and focusout and a re-hover still find it. Footnote backrefs
  // carry a title of their own but are not triggers (the classList check).
  var TRIGGER_SELECTOR =
    'abbr[title], abbr[' +
    STASH_ATTR +
    '], a[title], a[' +
    STASH_ATTR +
    '], a.footnote-ref';
  var TOOLTIP_ID = 'bartleby-tooltip';
  // The pointer needs a moment to travel from the trigger onto the tooltip, so a hide waits
  // this long and is cancelled if the pointer or focus returns to either.
  var HIDE_DELAY_MS = 120;

  // Place a floating element above its anchor, flipped below when there is no room above
  // and clamped to the viewport on both axes. Step 13's annotation popover reuses this.
  function positionFloating(anchor, floater) {
    var margin = 8;
    floater.style.left = '0px';
    floater.style.top = '0px';
    var anchorRect = anchor.getBoundingClientRect();
    var floaterRect = floater.getBoundingClientRect();
    var left = anchorRect.left + anchorRect.width / 2 - floaterRect.width / 2;
    var maxLeft = window.innerWidth - floaterRect.width - margin;
    left = Math.max(margin, Math.min(left, Math.max(margin, maxLeft)));
    var top = anchorRect.top - floaterRect.height - margin;
    if (top < margin) {
      top = anchorRect.bottom + margin;
    }
    var maxTop = window.innerHeight - floaterRect.height - margin;
    top = Math.max(margin, Math.min(top, Math.max(margin, maxTop)));
    floater.style.left = Math.round(left) + 'px';
    floater.style.top = Math.round(top) + 'px';
  }

  document.addEventListener('DOMContentLoaded', function () {
    var main = document.getElementById('main-content');
    if (main === null) {
      return;
    }

    var tooltip = document.createElement('div');
    tooltip.id = TOOLTIP_ID;
    tooltip.className = 'tooltip';
    tooltip.setAttribute('role', 'tooltip');
    tooltip.hidden = true;
    // Inside the main landmark, not the body, so the tooltip is always within a region and
    // axe-core stays clean while it is open. It is position: fixed, so it still floats over
    // the page.
    main.appendChild(tooltip);

    // The tooltip stays open while the pointer rests on the trigger or the tooltip
    // (pointerOn) or the trigger keeps focus (focusOn). It closes only once both are gone,
    // so a focus-opened tooltip survives unrelated pointer movement and a hover-opened one
    // survives while the pointer is over it (WCAG 2.2 SC 1.4.13 Persistent).
    var currentTrigger = null;
    var originalDescribedBy = null;
    var pointerOn = false;
    var focusOn = false;
    var hideTimer = null;

    function triggerFor(node) {
      if (node === null || typeof node.closest !== 'function') {
        return null;
      }
      // The tooltip's own content is never a trigger, so a titled link or abbr inside a
      // footnote tooltip is left alone (hovered, focused, or clicked) rather than opening a
      // nested tooltip and detaching itself (WCAG 1.4.13 Hoverable).
      if (tooltip.contains(node)) {
        return null;
      }
      var candidate = node.closest(TRIGGER_SELECTOR);
      if (candidate === null || candidate.classList.contains('footnote-backref')) {
        return null;
      }
      return main.contains(candidate) && !tooltip.contains(candidate) ? candidate : null;
    }

    function footnoteBody(trigger) {
      // The reference points at the matching list item in div.footnote by id; show a copy
      // without its back-link, and leave the footnote list itself in the page.
      var href = trigger.getAttribute('href') || '';
      var item = href.charAt(0) === '#' ? document.getElementById(href.slice(1)) : null;
      if (item === null) {
        return null;
      }
      var copy = item.cloneNode(true);
      var backref = copy.querySelector('a.footnote-backref');
      if (backref !== null) {
        backref.remove();
      }
      return copy.innerHTML;
    }

    function fillTooltip(trigger) {
      if (trigger.classList.contains('footnote-ref')) {
        var body = footnoteBody(trigger);
        if (body === null) {
          return false;
        }
        tooltip.innerHTML = body;
        return true;
      }
      // Park the native title in the script-owned attribute so the browser does not draw its
      // own tooltip on top of this one; it is restored on hide. An author's own data-title,
      // if any, is never read or written.
      var title = trigger.getAttribute('title');
      if (title !== null) {
        trigger.setAttribute(STASH_ATTR, title);
        trigger.removeAttribute('title');
      }
      var text = trigger.getAttribute(STASH_ATTR);
      if (text === null || text === '') {
        return false;
      }
      tooltip.textContent = text;
      return true;
    }

    function show(trigger) {
      if (trigger === currentTrigger) {
        return;
      }
      cancelHide();
      if (currentTrigger !== null) {
        hideNow();
      }
      if (!fillTooltip(trigger)) {
        return;
      }
      currentTrigger = trigger;
      originalDescribedBy = trigger.getAttribute('aria-describedby');
      trigger.setAttribute(
        'aria-describedby',
        originalDescribedBy === null ? TOOLTIP_ID : originalDescribedBy + ' ' + TOOLTIP_ID
      );
      tooltip.hidden = false;
      positionFloating(trigger, tooltip);
    }

    function hideNow() {
      if (currentTrigger === null) {
        return;
      }
      var trigger = currentTrigger;
      var moved = trigger.getAttribute(STASH_ATTR);
      if (moved !== null) {
        trigger.setAttribute('title', moved);
        trigger.removeAttribute(STASH_ATTR);
      }
      if (originalDescribedBy === null) {
        trigger.removeAttribute('aria-describedby');
      } else {
        trigger.setAttribute('aria-describedby', originalDescribedBy);
      }
      tooltip.hidden = true;
      tooltip.textContent = '';
      currentTrigger = null;
      originalDescribedBy = null;
      pointerOn = false;
      focusOn = false;
    }

    function cancelHide() {
      if (hideTimer !== null) {
        window.clearTimeout(hideTimer);
        hideTimer = null;
      }
    }

    // Hide only once neither the pointer nor the focus holds the tooltip open. The timer
    // re-checks the flags, so a hide scheduled for one trigger never closes the next one.
    function scheduleHide() {
      cancelHide();
      hideTimer = window.setTimeout(function () {
        if (!pointerOn && !focusOn) {
          hideNow();
        }
      }, HIDE_DELAY_MS);
    }

    function staysOpenToward(related) {
      return (
        related !== null &&
        ((currentTrigger !== null && currentTrigger.contains(related)) ||
          related === tooltip ||
          tooltip.contains(related))
      );
    }

    main.addEventListener('mouseover', function (event) {
      var trigger = triggerFor(event.target);
      if (trigger === null) {
        return;
      }
      if (trigger !== currentTrigger) {
        show(trigger);
      }
      if (currentTrigger === null) {
        return;
      }
      pointerOn = true;
      cancelHide();
    });

    main.addEventListener('mouseout', function (event) {
      // Act only when the pointer leaves the trigger the tooltip is shown for, so unrelated
      // pointer movement never schedules a hide for a focus-held tooltip (SC 1.4.13).
      if (currentTrigger === null || triggerFor(event.target) !== currentTrigger) {
        return;
      }
      if (staysOpenToward(event.relatedTarget)) {
        return;
      }
      pointerOn = false;
      scheduleHide();
    });

    // The tooltip is hoverable: resting the pointer on it keeps it open, and leaving it
    // schedules a hide unless the pointer returns to the trigger.
    tooltip.addEventListener('mouseover', function () {
      pointerOn = true;
      cancelHide();
    });
    tooltip.addEventListener('mouseout', function (event) {
      if (staysOpenToward(event.relatedTarget)) {
        return;
      }
      pointerOn = false;
      scheduleHide();
    });

    // Focus opens the tooltip without moving focus or changing context (WCAG 3.2.1); losing
    // focus schedules a hide. Both events bubble, so one delegated pair covers every trigger.
    main.addEventListener('focusin', function (event) {
      var trigger = triggerFor(event.target);
      if (trigger === null) {
        return;
      }
      if (trigger !== currentTrigger) {
        show(trigger);
      }
      if (currentTrigger === null) {
        return;
      }
      focusOn = true;
      cancelHide();
    });

    main.addEventListener('focusout', function (event) {
      if (currentTrigger === null || triggerFor(event.target) !== currentTrigger) {
        return;
      }
      focusOn = false;
      scheduleHide();
    });

    // Escape dismisses the tooltip without moving focus (WCAG 1.4.13).
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && currentTrigger !== null) {
        cancelHide();
        hideNow();
      }
    });

    // A tap outside the trigger closes it, so touch never leaves one stuck.
    document.addEventListener('pointerdown', function (event) {
      if (currentTrigger === null) {
        return;
      }
      var onTrigger = triggerFor(event.target) === currentTrigger;
      if (!onTrigger && !tooltip.contains(event.target) && event.target !== tooltip) {
        cancelHide();
        hideNow();
      }
    });
    // On scroll keep the tooltip pinned to its trigger rather than hiding it, so focusing a
    // trigger that scrolls into view does not dismiss the tooltip the same focus opened.
    window.addEventListener(
      'scroll',
      function () {
        if (currentTrigger !== null) {
          positionFloating(currentTrigger, tooltip);
        }
      },
      { passive: true }
    );
  });
})();
