// ABOUTME: Links content tab sets by label text: picking a tab picks the same-labeled tab in every set.
// ABOUTME: Shared across both themes; it reads pymdownx.tabbed markup by class and label text only.

(function () {
  // The text of a tab's label, trimmed and with runs of whitespace folded, so two sets whose
  // labels differ only in markup spacing still link.
  function labelText(label) {
    return label.textContent.replace(/\s+/g, ' ').trim();
  }

  // The labels of one set, excluding those of a set nested inside one of its panels. Both the
  // alternate style (labels in .tabbed-labels) and the default style (labels beside the inputs)
  // keep a set's own labels as children or grandchildren of the set element.
  function ownLabels(set) {
    var labels = [];
    var candidates = set.querySelectorAll('label[for]');
    for (var index = 0; index < candidates.length; index += 1) {
      if (candidates[index].closest('.tabbed-set') === set) {
        labels.push(candidates[index]);
      }
    }
    return labels;
  }

  function labelFor(input) {
    var set = input.closest('.tabbed-set');
    var labels = ownLabels(set);
    for (var index = 0; index < labels.length; index += 1) {
      if (labels[index].htmlFor === input.id) {
        return labels[index];
      }
    }
    return null;
  }

  function syncSets(source, text) {
    var sets = document.querySelectorAll('.tabbed-set');
    for (var setIndex = 0; setIndex < sets.length; setIndex += 1) {
      var set = sets[setIndex];
      if (set === source) {
        continue;
      }
      var labels = ownLabels(set);
      for (var index = 0; index < labels.length; index += 1) {
        if (labelText(labels[index]) !== text) {
          continue;
        }
        var input = document.getElementById(labels[index].htmlFor);
        // Setting checked from script fires no change event, so the sets never loop.
        if (input !== null && input.type === 'radio' && !input.checked) {
          input.checked = true;
        }
        break;
      }
    }
  }

  document.addEventListener('change', function (event) {
    var input = event.target;
    if (!(input instanceof HTMLInputElement) || input.type !== 'radio' || !input.checked) {
      return;
    }
    var source = input.closest('.tabbed-set');
    if (source === null) {
      return;
    }
    var label = labelFor(input);
    if (label === null) {
      return;
    }
    // Other sets can change height when their tab changes; a set above the one the reader
    // used would push it down the page. Measure before and scroll back by the shift.
    var before = source.getBoundingClientRect().top;
    syncSets(source, labelText(label));
    var shift = source.getBoundingClientRect().top - before;
    if (shift !== 0) {
      window.scrollBy(0, shift);
    }
  });
})();
