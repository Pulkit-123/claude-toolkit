# A seam that every other check missed

A local job portal: one person, five minutes most mornings. Three chunks: **Evaluate** a posting, **Decide** (bookmark, apply, skip), **Revisit** the shortlist.

Each chunk broke down cleanly. Every leaf was served. Nothing was orphaned or duplicated.

The seam question between Decide and Revisit: what happens to a bookmarked posting that expires while it sits in the shortlist? Decide owned bookmarking, Revisit owned pruning, the data pipeline owned marking things expired. Nobody owned the combination, and going deeper inside a chunk could never find it.

The fix:

- Revisit: an expired bookmark stays visible, says it has expired, and offers Remove.
- Revisit: the person decides to drop it or keep it as a record.
- Decide: the bookmark confirmation says the posting can expire at its source.
- Data rule: the nightly run never deletes a bookmarked row; it only changes its state.

The same screen through the states step: nothing bookmarked yet; one bookmark; all expired; source link dead but row alive; bookmarked company since blocked. None is a feature. Together they are the difference between finished and unfinished.
