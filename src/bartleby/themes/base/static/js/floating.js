// ABOUTME: The one positioner for a floating element beside its anchor, shared by tooltips.js and annotations.js.
// ABOUTME: Exposes window.bartlebyPositionFloating; base.html loads it before either script.

(function () {
  // Place a floating element above its anchor, flipped below when there is no room above
  // and clamped to the viewport on both axes. The element is position: fixed, so the
  // coordinates are viewport coordinates.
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

  window.bartlebyPositionFloating = positionFloating;
})();
