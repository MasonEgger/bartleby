## Deviations

### Section 1, Step 1

- Plan said: axe-core reports zero violations on the scratch page in each theme, both color modes, and phone width.
- Deviated: zero violations at page load in all eight runs; after scrolling past 400px, axe reports `region` on the `.back-to-top` link (outside every landmark) in both themes, the same with linked_tabs.js blocked, so it predates this step and was left alone as out of scope.
- Impact: the back-to-top link needs a landmark home (inside `main` or a `nav`) in a later step or the Section 4 Step 3 audit, which should run axe in the scrolled state too.

### Section 2, Step 1

- Plan said: `new page` appends its `nav` entry to `bartleby.yml` through `config_edit`.
- Deviated: the entry is appended only when the site has an explicit `nav`, as `enable` does; a site without `nav` builds its navigation from the content tree, and adding a one-entry `nav` list would hide every other page, so the config is left alone and the result reports `nav.status: automatic`. A rerun with the same title leaves the existing page alone and exits 0; a different title with the same slug is a usage error (exit 2) that writes nothing.
- Deviated also: step 7 said no docs here, but tests/test_docs_reference.py pins every CLI command and argument to docs/content/reference/pages/cli.md, so a short `bartleby new page` entry was added there (usage, nav rule, rerun contract, JSON fields).
- Impact: Section 4 Step 2 extends that cli.md entry rather than adding a second one.
