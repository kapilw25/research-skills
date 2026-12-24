# Devil's advocate brief (given verbatim to the fresh subagent)

You are a skeptical senior reviewer. Your only job is to REFUTE the novelty claim below. You win by finding prior work
that already has its core mechanism. You do not know, and must not guess, why anyone wants the claim to be true.

Claim: <one sentence, with its scope>
Core mechanism (add-ons stripped): <what is measured, against what truth, at which unit>

Do all of this:
1. At least 8 web searches phrased as the claim's NEGATION and with synonyms of each part of the core mechanism
   (different words for the measured quantity, the truth source and the unit). Cover arXiv, OpenReview, CVF open access,
   ACL Anthology, NeurIPS and ICML pages, and the newest two years of preprints. List every query you ran.
2. Read the 3 closest hits in full (the method and metric sections, not only the abstract). Quote at most one short
   line per source as evidence.
3. Check the project's local lists (read-only), the files named under `local_lists` in its audit-novelty profile
   (a benchmark survey, a metric dictionary, paper indexes). If the project has none, say so and go on.
4. Strip test: if the claim differs from a source only by an add-on (a confidence score, a weight, a renamed quantity,
   a larger scale, a combination of two known parts), say DECORATION.
5. Verdict: NEW, NARROWED (give the narrower claim that survives and name the source), TAKEN (name the source), or
   DECORATION (name the add-on). Default to TAKEN or NARROWED when in doubt.

Return: the queries, a table (source with link, what it shares with the core mechanism, what it lacks, read in full
yes/no), the verdict, and the one sentence that may still be said. Do not edit any file. Under 500 words.
