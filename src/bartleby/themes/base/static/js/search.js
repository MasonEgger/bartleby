/*
 * Bartleby search engine. Theme-neutral: fetches /search/search_index.json on
 * first use, queries it with lunr, and (with search.highlight on) marks matched
 * terms using DOM text nodes, never by assigning HTML strings.
 *
 * Loaded by base.html with `defer` ahead of Alpine when the `search` feature is
 * on. base.html sets data-highlight="true" on this script tag when the
 * `search.highlight` feature is on; this file reads it from document.currentScript.
 *
 * Public API: registers the Alpine component `bartlebySearch`. A theme's modal
 * markup binds to it with x-data="bartlebySearch()" and may use:
 *   state:    open (bool), query (string, bind with x-model), results (list of
 *             {title, snippet, href}), failed (bool), loading (bool)
 *   methods:  show() opens and loads the index, close() closes and returns focus
 *             (to x-ref="trigger" when present, else to whatever had focus before
 *             show()), search() runs the query (call on input), go() follows the
 *             first result, status() returns a message for a live region,
 *             mark(element, text) fills element with text, wrapping query terms
 *             in <mark class="search-hit"> when highlighting is on
 *   focus:    while open, Tab and Shift+Tab cycle inside the component's root
 *             element (the modal), so focus never leaves the dialog
 *   refs:     x-ref="trigger" (an opening button inside the modal's scope, optional)
 *             and x-ref="input" (the field)
 *   opening:  the component also opens on the `bartleby:search-open` window event.
 *             This file also registers a second Alpine component, `bartlebySearchTrigger`,
 *             for the header field (partials/search_trigger.html, outside the modal's
 *             scope). The field binds it with x-data and stays markup only; the
 *             component's init() dispatches the window event on click, on typing
 *             (skipping an IME composition, firing on compositionend instead), and on
 *             Enter or ArrowDown, carrying the field value in `detail.query`. show()
 *             seeds the modal query with it and runs the search once the index has
 *             loaded, leaving the caret at the end, and ignores a repeat event while
 *             already open so returnFocus keeps pointing at the field. "/" (when focus
 *             is not in an input, textarea, select, or contenteditable element) and
 *             Ctrl+K or Cmd+K open without seeding a query, as a bare event does: the
 *             modal keeps the query it last held (empty on the first open). Search
 *             stays reachable even if a theme override drops the field.
 * The theme owns every class name and all presentation.
 */
(function () {
  var script = document.currentScript;
  var highlightEnabled = script !== null && script.dataset.highlight === "true";
  var index = null;
  var docs = [];

  function termsOf(text) {
    return text.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean);
  }

  function patternOf(terms) {
    var escaped = terms
      .slice()
      .sort(function (left, right) { return right.length - left.length; })
      .map(function (term) { return term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); });
    return escaped.length ? new RegExp(escaped.join("|"), "giu") : null;
  }

  // Split text into plain and matched pieces; callers turn the pieces into nodes.
  function pieces(text, pattern) {
    var result = [];
    var cursor = 0;
    if (pattern) {
      pattern.lastIndex = 0;
      var match;
      while ((match = pattern.exec(text)) !== null) {
        if (match[0] === "") { pattern.lastIndex += 1; continue; }
        if (match.index > cursor) { result.push({ text: text.slice(cursor, match.index), hit: false }); }
        result.push({ text: match[0], hit: true });
        cursor = match.index + match[0].length;
      }
    }
    if (cursor < text.length) { result.push({ text: text.slice(cursor), hit: false }); }
    return result;
  }

  function fragmentOf(text, pattern) {
    var fragment = document.createDocumentFragment();
    pieces(text, pattern).forEach(function (piece) {
      if (piece.hit) {
        var mark = document.createElement("mark");
        mark.className = "search-hit";
        mark.textContent = piece.text;
        fragment.appendChild(mark);
      } else {
        fragment.appendChild(document.createTextNode(piece.text));
      }
    });
    return fragment;
  }

  function markPage(terms) {
    // Mark only the reading column, so navigation and the table of contents stay clean.
    var root = document.querySelector("[data-search-highlight-root]") ||
      document.querySelector("main article") || document.querySelector("main");
    var pattern = patternOf(terms);
    if (!root || !pattern) { return; }
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    var nodes = [];
    while (walker.nextNode()) {
      var parent = walker.currentNode.parentElement;
      if (parent && !parent.closest("script, style, textarea, mark")) { nodes.push(walker.currentNode); }
    }
    nodes.forEach(function (node) {
      var text = node.nodeValue || "";
      pattern.lastIndex = 0;
      if (pattern.test(text)) { node.replaceWith(fragmentOf(text, pattern)); }
    });
  }

  if (highlightEnabled) {
    document.addEventListener("DOMContentLoaded", function () {
      var carried = new URLSearchParams(window.location.search).get("h");
      if (carried) { markPage(termsOf(carried)); }
    });
  }

  document.addEventListener("alpine:init", function () {
    Alpine.data("bartlebySearch", function () {
      return {
        open: false,
        query: "",
        results: [],
        failed: false,
        loading: false,
        returnFocus: null,
        init: function () {
          var component = this;
          window.addEventListener("bartleby:search-open", function (event) { component.show(event.detail); });
          this.$root.addEventListener("keydown", function (event) { component.trap(event); });
          document.addEventListener("keydown", function (event) {
            if (component.open) { return; }
            var target = event.target;
            var typing = target instanceof HTMLElement &&
              (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));
            var slash = event.key === "/" && !typing && !event.ctrlKey && !event.metaKey && !event.altKey;
            var chord = (event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === "k";
            if (slash || chord) {
              event.preventDefault();
              component.show();
            }
          });
        },
        show: function (detail) {
          // A second open event (the header field can dispatch compositionend then input
          // for one edit) must not overwrite returnFocus with the modal's own input, or
          // close() would focus a hidden element and keyboard focus would be lost.
          if (this.open) { return; }
          this.returnFocus = document.activeElement;
          this.open = true;
          var initial = detail && typeof detail.query === "string" ? detail.query : "";
          if (initial) { this.query = initial; }
          this.load();
          this.$nextTick(function () {
            var input = this.$refs.input;
            input.focus();
            if (initial) {
              input.setSelectionRange(input.value.length, input.value.length);
              this.search();
            }
          }.bind(this));
        },
        trap: function (event) {
          if (!this.open || event.key !== "Tab") { return; }
          var focusable = Array.prototype.filter.call(
            this.$root.querySelectorAll("a[href], button, input, [tabindex]:not([tabindex='-1'])"),
            function (element) { return element.offsetParent !== null; }
          );
          if (!focusable.length) { return; }
          var first = focusable[0];
          var last = focusable[focusable.length - 1];
          if (event.shiftKey && document.activeElement === first) {
            event.preventDefault();
            last.focus();
          } else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first.focus();
          }
        },
        close: function () {
          this.open = false;
          var target = this.$refs.trigger || this.returnFocus;
          if (target instanceof HTMLElement) { target.focus(); }
        },
        load: function () {
          if (index || this.loading) { return Promise.resolve(); }
          this.loading = true;
          var component = this;
          return fetch("/search/search_index.json")
            .then(function (response) {
              if (!response.ok) { throw new Error("search index " + response.status); }
              return response.json();
            })
            .then(function (payload) {
              docs = payload.docs;
              index = lunr(function () {
                this.ref("id");
                this.field("title", { boost: 10 });
                this.field("tags", { boost: 5 });
                this.field("text");
                docs.forEach(function (doc, position) {
                  this.add({ id: String(position), title: doc.title, tags: (doc.tags || []).join(" "), text: doc.text });
                }, this);
              });
              component.failed = false;
              if (component.query) { component.search(); }
            })
            .catch(function () { component.failed = true; component.loading = false; });
        },
        search: function () {
          var terms = termsOf(this.query);
          if (!terms.length || !index) { this.results = []; return; }
          var pattern = patternOf(terms);
          var hits = index.query(function (query) {
            terms.forEach(function (term) {
              query.term(term, { wildcard: lunr.Query.wildcard.TRAILING, presence: lunr.Query.presence.REQUIRED });
            });
          });
          this.results = hits.slice(0, 10).map(function (hit) {
            var doc = docs[Number(hit.ref)];
            var lowered = doc.text.toLowerCase();
            var first = terms.reduce(function (best, term) {
              var found = lowered.indexOf(term);
              return found >= 0 && (best < 0 || found < best) ? found : best;
            }, -1);
            var start = Math.max(0, first - 60);
            var snippet = first < 0 ? doc.text.slice(0, 140) : doc.text.slice(start, start + 160);
            var parts = doc.location.split("#");
            var carried = highlightEnabled ? "?h=" + encodeURIComponent(terms.join(" ")) : "";
            return {
              title: doc.title,
              snippet: (start > 0 ? "..." : "") + snippet + (doc.text.length > start + 160 ? "..." : ""),
              href: parts[0] + carried + (parts.length > 1 ? "#" + parts[1] : "")
            };
          });
        },
        go: function () {
          if (this.results.length) { window.location.href = this.results[0].href; }
        },
        status: function () {
          if (this.failed) { return "Search is unavailable. Reload the page to try again."; }
          if (!termsOf(this.query).length) { return ""; }
          if (!this.results.length) { return "No results for \"" + this.query + "\""; }
          return this.results.length + (this.results.length === 1 ? " result" : " results");
        },
        mark: function (element, text) {
          element.replaceChildren(highlightEnabled ? fragmentOf(text, patternOf(termsOf(this.query))) : document.createTextNode(text));
        }
      };
    });

    // The header search field. It sits outside the modal's scope, so it opens the modal
    // with the bartleby:search-open window event, carrying what the reader typed in
    // detail.query. A theme's partials/search_trigger.html is markup only and binds this.
    Alpine.data("bartlebySearchTrigger", function () {
      return {
        init: function () {
          var field = this.$el;
          function reveal(clear) {
            window.dispatchEvent(new CustomEvent("bartleby:search-open", { detail: { query: field.value } }));
            if (clear) { field.value = ""; }
          }
          field.addEventListener("click", function () { reveal(false); });
          field.addEventListener("input", function (event) { if (!event.isComposing) { reveal(true); } });
          field.addEventListener("compositionend", function () { reveal(true); });
          field.addEventListener("keydown", function (event) {
            if (event.key === "Enter" || event.key === "ArrowDown") {
              event.preventDefault();
              reveal(false);
            }
          });
        }
      };
    });
  });
})();
