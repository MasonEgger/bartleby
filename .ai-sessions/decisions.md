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
