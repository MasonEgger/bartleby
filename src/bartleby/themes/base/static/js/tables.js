// ABOUTME: Sorts each data table on a page that has one with the bundled tablesort, no CDN.
// ABOUTME: Skips a numbered code block's layout table and makes each header keyboard-operable.

document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("table").forEach(function (table) {
    if (!table.tHead) {
      return;
    }
    if (table.classList.contains("highlighttable")) {
      return;
    }
    new Tablesort(table);
    // tablesort sets aria-sort and role on the header cells but leaves them off
    // the tab order and deaf to the keyboard, so make each sortable header
    // focusable and sort it on Enter or Space. tablesort also announces a sort
    // order only once a sort happens, so seed each header with aria-sort="none"
    // and restore that cue after a sort for every header that is not the active
    // one, which keeps an unsorted sortable column announced as sortable.
    var sortableHeaders = [];
    table.tHead.querySelectorAll("th").forEach(function (header) {
      if (header.getAttribute("data-sort-method") === "none") {
        return;
      }
      sortableHeaders.push(header);
      header.classList.add("sortable");
      header.setAttribute("tabindex", "0");
      header.setAttribute("aria-sort", "none");
      header.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          header.click();
        }
      });
    });
    table.addEventListener("afterSort", function () {
      sortableHeaders.forEach(function (header) {
        if (!header.hasAttribute("aria-sort")) {
          header.setAttribute("aria-sort", "none");
        }
      });
    });
  });
});
