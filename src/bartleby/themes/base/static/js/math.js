// ABOUTME: Typesets math on a page that uses it with the bundled KaTeX, no CDN.
// ABOUTME: Runs KaTeX auto-render over each .arithmatex element for the arithmatex delimiters.

document.addEventListener("DOMContentLoaded", function () {
  var options = {
    delimiters: [
      { left: "\\(", right: "\\)", display: false },
      { left: "\\[", right: "\\]", display: true }
    ],
    throwOnError: false
  };
  document.querySelectorAll(".arithmatex").forEach(function (element) {
    renderMathInElement(element, options);
  });
});
