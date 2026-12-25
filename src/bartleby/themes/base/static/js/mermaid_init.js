// ABOUTME: Draws each markwright pre.mermaid block with the vendored Mermaid in the page's color mode.
// ABOUTME: Keeps every block's source and draws it again when the reader switches color mode.

(function () {
  var mermaid = window.mermaid;
  var blocks = Array.prototype.slice.call(document.querySelectorAll('pre.mermaid'));
  if (mermaid === undefined || blocks.length === 0) {
    return;
  }

  // Mermaid replaces a block's text with the drawn svg, so the source is kept here to draw
  // the diagram again in the other color mode.
  var sources = blocks.map(function (block) {
    return block.textContent;
  });
  var root = document.documentElement;
  var drawnTheme = null;
  var drawing = null;

  function mermaidTheme() {
    return root.dataset.theme === 'dark' ? 'dark' : 'default';
  }

  function draw() {
    var theme = mermaidTheme();
    if (theme === drawnTheme) {
      return Promise.resolve();
    }
    drawnTheme = theme;
    blocks.forEach(function (block, index) {
      block.textContent = sources[index];
      block.removeAttribute('data-processed');
    });
    mermaid.initialize({ startOnLoad: false, securityLevel: 'strict', theme: theme });
    // A diagram with a syntax error draws Mermaid's own error message in its block, so the
    // rejection run would add is suppressed rather than left as an uncaught page error.
    return mermaid.run({ nodes: blocks, suppressErrors: true });
  }

  // One draw at a time: a switch during a draw waits for it, then draws in the latest mode.
  function redraw() {
    drawing = (drawing || Promise.resolve()).then(draw, draw);
  }

  new MutationObserver(redraw).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
  redraw();
})();
