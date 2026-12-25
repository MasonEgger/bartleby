## Deviations

### Section 1, Step 1

- Plan said: axe-core reports zero violations on the scratch page in each theme, both color modes, and phone width.
- Deviated: zero violations at page load in all eight runs; after scrolling past 400px, axe reports `region` on the `.back-to-top` link (outside every landmark) in both themes, the same with linked_tabs.js blocked, so it predates this step and was left alone as out of scope.
- Impact: the back-to-top link needs a landmark home (inside `main` or a `nav`) in a later step or the Section 4 Step 3 audit, which should run axe in the scrolled state too.
