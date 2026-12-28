# Decisions

- D-0001 (2026-12-19): spec.md fails the 0.7.11 checker (section order, no Invariants, no Upcoming line, no Feature Status table). Rebuild Goals into feature entries and add the missing sections, or add the legacy line and restore section order only?
  Answer: Full rebuild.
  Rebuild Goals into a Feature Status table plus one entry per feature, add Invariants and Upcoming, restore the canonical order, and reconcile every claim against the code.
- D-0002 (2026-12-19): Does the proposed Feature Status table (26 features; State values Released, Changed since 0.1.0, Unreleased) work as the skeleton for Goals?
  Answer: Yes, use it as proposed.
- D-0003 (2026-12-19): How should the Upcoming list carve up the remaining Goal 10 work (Steps 6-18 of the current plan.md)?
  Answer: One item, named reference features, covering Steps 6-18.
  Step 6 (code line selection) is uncommitted and counts as not built.
- D-0004 (2026-12-19): The old spec says `--full-config` writes every option at its default; the code writes it over the starter config (starter values kept, content types and taxonomies as a commented-out example). Which does the spec record?
  Answer: The code is right; the overlay is the intended behavior.
- D-0005 (2026-12-19): Validation is hand-written and tied to the schema only by tests, and an unknown nested key in bartleby.yml loads silently while --set refuses the same path. Record as designed, or as a known gap against the one-schema contract?
  Answer: Known gap; one schema stays the contract.
- D-0006 (2026-12-19): A site with no content types still writes an empty combined feed at the root. Accepted behavior, or a known gap?
  Answer: Known gap; the contract is that no combined feed is written when no enabled type has feeds.
- D-0007 (2026-12-19): How should the spec carry shortfalls that nothing is scheduled to fix?
  Answer: Keep every one as a Known gap sentence in its entry, and add one Deferred roadmap line, gap cleanup, saying they wait for a plan.
- D-0008 (2026-12-19): Should the rules that live only in Mason's private global config (never commit or merge to main, signed commits, one sentence per line, Title Case headings) go in the repo's Invariants beside the rules the repo already states?
  Answer: Yes, the repo rules plus those.
  The rule about not naming two competing tools stays out, since it lives only in private memory and the spec is public.
- D-0009 (2026-12-19): generate-skill writes flat files under .claude/skills, not a name/SKILL.md layout. Record as the contract, a known gap, or promote the rework to Upcoming?
  Answer: Known gap; the skill generation rework stays Deferred as the fix.
- D-0010 (2026-12-19): The old spec says focusing the header search field opens the dialog; the code opens it on click, typing, Enter, and ArrowDown and never on bare Tab focus (WCAG 2.2 SC 3.2.1). Which does the spec record?
  Answer: The code is right; bare Tab focus never opens the dialog.
- D-0011 (2026-12-19): Both themes style buttons and card grids through the mkdocs-material class names md-button and grid cards. What happens to them when markwright's own button and grid contracts land?
  Answer: Keep both; the class names stay a supported authoring path, and the no-alias rule covers config vocabulary only.
- D-0012 (2026-12-25): What change does this brainstorm add to the spec?
  Answer: One Upcoming item named gap cleanup that fixes the must-fix Known gaps, starting from the triage proposal of 2026-12-24 (six packages: First-Run Truth, Typos Are Loud, No Tracebacks, JSON Contract Holds, No Silent Overwrites, One Render Path).
  The back-to-top row and the "ships no math renderer" docs row are dropped as already fixed.
  Two gaps found since are added: serve does not watch a site markwright.icons.packs directory, and no test lints a scaffold under material.
  Each gap is verified against the code at HEAD before its Planned sentence is written.
- D-0013 (2026-12-25): Which Goals entries does the gap cleanup item touch, for the drift check and the Planned sentences?
  Answer: Seventeen entries and 29 Known gaps, as listed: Configuration, Scaffold, Content Types, Content and Front Matter, URLs and Assets, Markdown Pipeline, Shortcodes, Navigation, Taxonomies and Listings, Reference Features, Agent Surface, Plugins and Hooks, Build Pipeline, Dev Server, CLI and Errors, Feeds Sitemap and SEO, and Skill Generation.
  The template-context.md usage flags gap in Reference Features is in scope.
- D-0014 (2026-12-25): The item name gap cleanup is already the Deferred line that holds every uncovered Known gap. Where do the gaps this item does not fix wait?
  Answer: Mason said to do what makes sense, and that every gap is closed before the release. Choice made: gap cleanup moves to Upcoming for the must-fix gaps, and the Deferred line is renamed remaining gaps, holding every Known gap no Upcoming item covers, all to be closed before 0.2.0.
  The remaining gaps get their own brainstorm after gap cleanup ships, because several need design decisions.
  Supersedes: D-0007
- D-0015 (2026-12-25): Should the Known gap about the vendored tablesort header (5.2.1) versus its package (5.3.0) be restored?
  Answer: Mason said to do what makes sense. Choice made: no. The file is the upstream 5.3.0 build, ACKNOWLEDGMENTS.md records both numbers, and nothing on Bartleby's side falls short.
- D-0016 (2026-12-26): The spec's Known gap says enable accepts any SHAPE for an existing content type name, but argparse refuses a SHAPE that is not a defined shape (cli.py:582). Which side is right?
  Answer: The spec is wrong; reword it as current behavior.
  SHAPE must be a defined shape, checked by argparse; for an existing name the shape is echoed in the JSON and not applied. It stays out of gap cleanup.
- D-0017 (2026-12-26): Three errors carry no fix hint and no Known gap records them: the empty title (metadata.py:65), the strict cross-reference failure (build.py:701, and the validate E004 line), and the co-located asset in a shared directory (build.py:812). Which side is right?
  Answer: The code is wrong; fix it in gap cleanup.
  Each of the three carries a fix hint through format_error, and a test holds the rule that every labeled error has a hint.
- D-0018 (2026-12-26): serve prints plain text under --output json and ignores --quiet, so the rule that --output json is the stable machine contract fails for serve; the triage had this as fix-later. Which side is right?
  Answer: The code is wrong; fix it in gap cleanup.
  Under --output json, serve prints the same JSON lines as --events, and --quiet drops the startup lines in text mode.
- D-0019 (2026-12-26): A nav entry names a .md file that does not exist. What should the build do?
  Answer: Fail with a config error that names the entry and carries a closest-match hint, in build, validate, and serve rebuilds.
- D-0020 (2026-12-26): render and validate must share the build's load, prepare, and body-render phases to print the HTML the build embeds. That makes both fire plugin hooks, and makes render PATH render every page body to print one. Accept both?
  Answer: Yes, one path with hooks.
  render and validate fire the same events as lint, with on_startup receiving render or validate as the command.
- D-0021 (2026-12-26): A hook exception and any exception outside the labeled types print a traceback today. How should the two report, given that the error code list is a stable contract?
  Answer: Two new codes. plugin_error for an exception inside a hook (the hook file and event named, exit 1, on_build_error and on_shutdown still fire), and internal_error for anything else (exit 1).
  Both print a JSON error object under --output json, and BARTLEBY_DEBUG shows the traceback.
- D-0022 (2026-12-26): With ai.markdown_variants false, llms.txt links and md_url in content-index.json point at index.md files the build does not write. What should the agent files say?
  Answer: Point at the HTML page. llms.txt entries link to the page's absolute HTML URL, md_url is null with the key kept, and schema.json drops resources.llms_txt when ai.llms_txt is off.
- D-0023 (2026-12-26): Do the gap behaviors Claude decided on Mason's "do what makes sense" stand (unknown nested config key is a config error; an external nav URL passes through; a draft or excluded nav target is left out with a warning; a mkdocs-shape markdown_extensions entry and an extension that cannot be imported are config errors; float and mapping metadata are kept and null is absent; a non-ISO date is a metadata error; an unknown url_format placeholder is a config error and a dateless date placeholder a page error; a shared output URL fails the build; a bundle index takes its directory name as slug; terms that share a slug merge under the first spelling; the listing intro file is never also a static page; no combined feed or head link without a feed-bearing type; new post writes its title through the YAML writer; a shortcode Jinja error is a labeled page error; an argparse error under JSON is one JSON object; a failed build's JSON lists every page error; build warnings are filled; validate reports a real line or null and puts markwright diagnostics in warnings; content list refuses an unknown type and the agent command errors gain hints; the strict help text and ops skill line say cross-references only; serve watches site icon pack directories; template-context.md lists all eight flags under a test; both scaffold shapes are linted under material)?
  Answer: All stand.
- D-0024 (2026-12-26): Which neighbors of the gap work join gap cleanup, and which wait?
  Answer: The proposed sort is right. Now: a non-boolean draft value is a metadata error, serve watches a custom authors_file path, and CI runs just check in ci.yml and publish.yml.
  Later, under remaining gaps or the release checklist: a float metadata schema type, listing URLs that follow path or url_base, shortcodes in a listing intro, strict mode covering more warnings, and the version bump, the release, and the duplicate 0.1.0 CHANGELOG heading.
- D-0025 (2026-12-26): Mason asked whether catching hook exceptions and unlabeled exceptions swallows errors. How do plugin_error and internal_error report?
  Answer: A user's mistake becomes a named error with a fix hint and no traceback, raised from the original exception. A hook exception (plugin_error) or an unlabeled exception (internal_error) is caught only at the outermost CLI boundary, which prints the labeled line and then the full traceback on stderr every time, prints the JSON error object on stdout under --output json, fires on_build_error and on_shutdown, and exits 1.
  Nothing is hidden behind BARTLEBY_DEBUG for those two codes.
  Supersedes: D-0021
- D-0026 (2026-12-26): Should Rules Every Feature Follows gain a bullet that nothing is dropped or overwritten in silence, and does Available tooling change for this item?
  Answer: Mason raised no objection to the bullet and left the call to Claude. Choice made: add the bullet (a config key, a front matter value, a nav target, or an output URL that Bartleby cannot use as written is an error or a warning that names it), add no Invariants, and leave Available tooling unchanged.
- D-0027 (2026-12-26): validate will report a page whose body fails to render, and its codes stop at E004. Which code does a render failure get?
  Answer: A fifth code, E005, for a render failure (an unknown shortcode, a shortcode error).
- D-0028 (2026-12-28): What does the next item build?
  Answer: One Upcoming item named `decided fixes`, holding the five Known gaps whose fix Mason chose on 2026-12-28, plus a record that refusing a non-UTF-8 path argument stays as built.
- D-0029 (2026-12-28): A co-located index.html beside a page, or static/<url>/index.html, replaces the rendered page with no message. Keep it, warn, or fail like a URL collision?
  Answer: Warn. The static file still wins, and the build logs one warning that names both files.
- D-0030 (2026-12-28): spec.md does not say what draft: true on a listing intro means. Does it hide the intro, or have no effect?
  Answer: Draft hides the intro. It is left out unless drafts are included, and the build no longer fails on it.
- D-0031 (2026-12-28): A print() in a hook lands on stdout ahead of the JSON object under --output json. Send hook stdout to stderr, or document that hooks must not print?
  Answer: Send hook stdout to stderr while hooks run, so --output json stays one object.
- D-0032 (2026-12-28): A request during the output swap gets a 404, which makes the path-theme rebuild test fail at random. Hold requests during the swap, or accept the window?
  Answer: Accept the window. The server stays as it is, and the test polls through the 404.
- D-0033 (2026-12-28): validate checks metadata and template: before any hook runs, so a field a hook supplies is E001 or E003 while build and render pass. Check after hooks, or keep it and document it?
  Answer: Check after hooks, so validate agrees with build and render.
- D-0034 (2026-12-28): A path argument whose name is not valid UTF-8 (--config, export --file, theme eject --to) is refused with a usage error, and --config under such a directory built before. Keep the refusal or restore it?
  Answer: Keep the refusal.
- D-0035 (2026-12-28): Which Goals entries and rules does the drift check cover for decided fixes?
  Answer: URLs and Assets, Taxonomies and Listings, Plugins and Hooks, Dev Server, CLI and Errors, and Build Pipeline, plus four rules: nothing dropped or overwritten in silence, results on stdout, --output json as the contract, and published decided in one place.
- D-0036 (2026-12-28): A static/ file at a generated path (sitemap.xml, llms.txt, feed.xml, schema.json, a Markdown variant, the search index) is replaced by the generated file with no message, and static/404.html replaces the rendered 404 with no message. Fold into decided fixes, record a Known gap, or narrow the rule?
  Answer: Fold into decided fixes. Whenever a static file and a file the build writes land on the same path, one warning names both files and says which won; static/robots.txt stays the documented override with no warning.
- D-0037 (2026-12-28): A front matter slug on a page whose content type has neither url_base nor url_format is ignored with no message. Warn, record a Known gap, make slug work, or narrow the rule?
  Answer: Make slug work. On the path-based default, slug replaces the last path segment of the page's URL.
- D-0038 (2026-12-28): A directory holds a listing intro, one post, and an image, and the build fails because the intro counts as a second page. Who owns the image?
  Answer: The listing owns it. A file beside a listing intro is copied to the listing's URL, and an intro in a directory never causes the shared-directory failure, draft or not.
- D-0039 (2026-12-28): Mason described three page states: live (no key), draft (draft: true), and hidden (hidden: true, a live path that is in no nav). Bartleby has no hidden key. Does it join decided fixes, and how far does hidden reach?
  Answer: It joins, since Hugo's `build: list: never` is a reference for it. hidden defaults to false; a hidden page is rendered at its URL and left off every list, like Hugo: the nav, listings and taxonomy pages, feeds, the sitemap, search, llms.txt, and content-index.json.
- D-0040 (2026-12-28): The listing code tests page.draft itself, outside the one shared place the rule names. Fix it in this item, record a Known gap, or reword the rule?
  Answer: Mason answered with the hidden design and did not pick. Choice made: fix it in this item, because draft and hidden need one shared decision for what is built and what is listed, and listings call it like every other feature.
- D-0041 (2026-12-28): With no url_base or url_format, which pages does a front matter slug apply to?
  Answer: Every page. slug replaces the last path segment of the URL for any page, in a content type or not, and for an index.md it replaces the directory name.
- D-0042 (2026-12-28): Does the hook stdout redirect apply only under --output json, or always?
  Answer: Always. While a hook runs or a hook file is imported, what it prints goes to stderr in every output mode.
- D-0043 (2026-12-28): How do content list, content get, and export treat a hidden page?
  Answer: Listed and marked. content list and content get show a hidden page with `hidden: true`, and export leaves it out, matching content-index.json.
- D-0044 (2026-12-28): Do the smaller hidden rules stand (a hidden page keeps its Markdown variant and JSON-LD, adds no taxonomy terms, gets no previous or next links, is not a lint orphan finding, links to it resolve, an explicit nav entry naming it is left out with a warning, and hidden on a listing intro has no effect and logs a warning)?
  Answer: All stand.
- D-0045 (2026-12-28): Where do the neighbors of decided fixes go: a noindex robots meta tag on hidden pages, a per-content-type hidden default, scheduled publishing by date, redirects or aliases for a page whose slug moved its URL, and --strict failing on the new warnings?
  Answer: Defer all five.
- D-0046 (2026-12-28): Do Available tooling and Invariants change for decided fixes?
  Answer: No. The validator consults python:python for code and tests and the three content-design skills for docs pages, no MCP applies, and no Invariant is added.
- D-0047 (2026-12-28): The spec says render --format metadata prints the parsed front matter, and the code prints only title, date, description, and authors. Which side is right?
  Answer: The code is wrong; fix it in decided fixes. The metadata that render prints holds every front matter key.
- D-0048 (2026-12-28): The spec says a nav entry that links to a disabled content type logs a warning, and the code warns only when the type's name equals its path. Which side is right?
  Answer: The code is wrong; record a Known gap for the remaining gaps plan.
