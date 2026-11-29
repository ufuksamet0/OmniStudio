# DESIGN_SYSTEM — OmniStudio

Accent `#D946E9`; light bg #F8FAFC / surface #FFFFFF / text #0F172A / muted #64748B / border #E2E8F0;
dark bg #0B1020 / surface #131B2D / text #E5E7EB / muted #94A3B8 / border #293449.
Semantic ok #15803D / warn #B45309 / err #B91C1C (AA pairs); never color alone — badges carry text.
Type: Inter/system 12/14/16/20/24; mono for ids/scores/paths. Spacing 4/8/12/16/24/32/48; radius 10; progress bar 8px.
Components (`app/components/ui.tsx`): Badge (toneFor incl. `installed`), ErrorPanel (role=alert), Empty, CommitField (commit-on-Enter/blur — per-keystroke fetching caused a last-write-wins 401 race in 05, avoided here from the start).
Nav: sidebar 240px, `aria-current`, skip link, focus-visible ring, reduced-motion kill-switch, 320px-safe grids.
