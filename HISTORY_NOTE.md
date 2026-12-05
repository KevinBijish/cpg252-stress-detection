# History note

On 2026-12-05 the git history of this repository was rewritten (with git-filter-repo),
only to remove a personal name. The name appeared in:

- one file path: an early marker-test quality report, now
  `reports/gdf_quality/markertest06.json` throughout history (the name a later commit
  already gave it);
- some lines of documentation, tests and `manifest.csv` that referred to that file;
- one commit message.

Each occurrence was replaced with the neutral name a later commit had already used
(`markertest06`, and `NO_EVENT_TABLE` for one test variable). Nothing else changed: all
author and commit dates, authors, and every other file's contents are unchanged, and the
final file tree is identical to the original's. The commit that originally did the
rename is kept, now empty, so the commit count is unchanged.

Because rewriting changes commit hashes, the old-to-new hashes are listed in
`docs/commit-map.csv`.

On 2026-12-05 trailer lines naming an AI co-author were also removed from commit messages; nothing else changed.
