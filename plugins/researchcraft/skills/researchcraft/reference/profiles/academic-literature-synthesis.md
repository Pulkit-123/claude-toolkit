# Academic and scientific literature synthesis

No rich instance of this exact task yet in the user's own research history — coursework references
academic frameworks and cites individual papers, but there's no evidenced case of running a full pass
across a *body* of peer-reviewed literature to adjudicate study quality and state a consensus. Built
primarily from external methodology research (systematic-review standards, publication-bias
literature) rather than mined history, the way writecraft handles its own untested profiles
(`linkedin-social.md`, `investor-updates-pitch.md`): a considered, sourced default rather than a
battle-tested one. This profile should be corrected against real evidence the first time it actually
runs.

This is a synthesis task: given a question with a plausible scientific or scholarly answer
("does X actually improve Y," "what does the evidence say about Z"), find and weigh the relevant
peer-reviewed literature, assess how much confidence the body of evidence actually supports, and
report a state-of-the-art view rather than a single paper's finding dressed up as settled
science.

## What this is not

- **Not `market-competitive-vendor-research.md`.** That profile's Tier 1 evidence is company
  filings, DRHPs, MCA disclosures, and named structured interviews — real-world commercial
  primary sources whose main risk is an obvious commercial agenda. This profile's Tier 1 evidence
  is peer-reviewed literature, and the central risk is the opposite shape: an agenda is *not*
  usually visible, and a methodological weakness hides behind a peer-review stamp that reads as
  an automatic quality signal when it isn't one.
- **Not writecraft's academic-writeup handoff** (`academic-writeup.md`). That document governs
  citing sources correctly inside a case write-up's prose — a citation-formatting and
  academic-integrity discipline applied to a deliverable that's otherwise already written. This
  profile is the work that has to happen *before* any citation gets chosen: deciding whether a
  body of literature actually supports a claim, at what strength, with what caveats. Dropping a
  well-formatted quote into a paragraph is not literature synthesis; deciding whether the field
  has actually converged on a finding is a different, harder task that has to happen first.
  Citing academic frameworks in written work is not evidence of having run this profile's
  evaluation task.
- **Not a single-claim check.** Verifying one already-selected paper or citation against the
  record is `process.md` mode 4 (claim/critique verification) — narrower and mechanically simpler
  than this profile, which is about building a view across many studies, some of which disagree.

## Study quality at a glance, before a finding gets used

A finding doesn't earn a mention just because it comes from a published paper. Screen each study
on, at minimum:

- **Sample size and statistical power.** A significant result from n=24 carries far less weight
  than the same effect size from n=2,400 — small samples produce noisy, unstable effect-size
  estimates even when correctly analyzed, and are disproportionately likely to be the ones that
  fail to replicate (see below).
- **Methodology and design.** Randomized controlled trial with a real control group outranks a
  correlational or observational design for causal claims; within observational work, whether
  confounders were addressed at all is the next thing to check. A pre-registered design (the
  hypothesis and analysis plan committed to before seeing the data) outranks a post-hoc analysis
  presented as if it were the original question — a result that survives pre-registration is
  categorically more trustworthy than one found by trying several analyses and reporting the one
  that worked.
- **Peer-review status.** Peer review is a floor, not a ceiling: it screens out gross errors and
  unreviewed claims, but reviewers do not typically re-run the analysis, verify the data, or
  check that the stated sample size delivers adequate power. A preprint (not yet peer-reviewed)
  is not automatically wrong, but it should be flagged as such explicitly rather than presented
  with the same confidence as a peer-reviewed paper.
- **Replication status.** Has anyone else run this study, or a close variant, and gotten the same
  result? A single unreplicated finding — however well-designed — is provisional by nature. The
  Open Science Collaboration's 2015 *Science* study attempted to replicate 100 psychology studies
  from three major journals using original materials and high-powered designs: 97% of the
  original studies had reached statistical significance, but only 36% of the replications did,
  and replicated effect sizes averaged roughly half the original magnitude (Open Science
  Collaboration, "Estimating the Reproducibility of Psychological Science," *Science*, Aug 2015).
  That gap is the single best empirical argument for never treating "published and significant"
  as a synonym for "true and stable."

## One study is not scientific consensus

Treat an individual study, however well-designed, as one data point rather than a verdict — this
is Constitution §13's confidence axis applied at its sharpest here: a single unconfirmed source
should be hedged explicitly ("one study found X; it has not been independently replicated"), not
stated as if the field had settled the question. Consensus is a claim about a *body* of evidence
converging, not about the most recent or most-cited single paper. Two independent, well-powered
studies from different research groups landing on the same effect is a meaningfully stronger
claim than one large study alone — this is the same independence test Constitution §6 already
applies to triangulating business sources (different method, different origin, different
institution), imported directly into the academic-literature setting.

## Systematic-review and meta-analysis literacy

A systematic review and a meta-analysis are frequently cited as if they were the strongest
possible evidence, and they usually are — but only when their own limitations are also
understood, not treated as beyond scrutiny.

- **What a meta-analysis actually aggregates**: individual studies' effect sizes, pooled and
  weighted (typically by sample size or inverse-variance precision) into one combined estimate.
  It is a statistical combination of what already exists, not new data — a meta-analysis of
  poor-quality studies produces a precise-looking number built on a weak foundation. The Cochrane
  Handbook for Systematic Reviews of Interventions governs how a review should actually be
  conducted (search strategy, inclusion/exclusion criteria, risk-of-bias assessment per study);
  the PRISMA 2020 statement (Page et al., *BMJ*/*Systematic Reviews*, 2021) governs how a
  completed review should be *reported* — the two are complementary, not interchangeable, and a
  review that follows PRISMA's reporting checklist without following the Handbook's conduct
  standards can still be methodologically weak underneath a well-formatted writeup.
- **Heterogeneity**: whether the pooled studies are actually similar enough to combine in the
  first place — different populations, different measurement instruments, or different
  intervention doses can make a single pooled effect size a distortion rather than a summary (the
  "apples and oranges" problem). PRISMA 2020 specifically calls for reporting how heterogeneity
  among the included studies was explored (e.g., subgroup analysis, meta-regression) — a review
  that pools without addressing this is skipping a required step, not taking a shortcut.
- **Publication bias / the file-drawer problem**: studies with null or non-significant results
  are systematically less likely to be submitted or accepted for publication than studies with
  significant results, which biases the published literature — and therefore any meta-analysis
  built from it — toward overstating real effects. Robert Rosenthal named this the "file drawer
  problem" in 1979 and proposed a fail-safe-N calculation to estimate how many unpublished null
  studies would be needed to overturn a pooled finding; the underlying risk it describes (unseen,
  unpublished contrary evidence sitting in file drawers) is the standing reason a meta-analysis's
  own funnel-plot or bias-assessment section is worth checking, not just its headline pooled
  effect.
- **GRADE**: the certainty-of-evidence framework Cochrane reviews use to rate a body of evidence
  as high, moderate, low, or very low, based on study design, risk of bias, inconsistency
  (heterogeneity), indirectness, and imprecision, alongside publication-bias risk. This is the
  same GRADE logic Constitution §1 already invokes for tiering generally ("a lower-tier source
  can still contribute... but it gets graded down explicitly rather than averaged in at equal
  weight") — GRADE is where that instinct was formalized first, and it applies with full force to
  reading a meta-analysis's own confidence rating rather than just its point estimate.

## Connecting to Constitution's tiering: tier is not a rubber stamp

Constitution §1 already specifies the qualifier that matters here precisely: Tier 1 is
"peer-reviewed papers **with visible methodology**" — the clause doing the real work, not a
throwaway. A peer-reviewed paper with a small, underpowered sample, no real control group, or an
undisclosed post-hoc analysis does not automatically clear Tier 1 just because it cleared peer
review; peer review screens for gross error, not for adequate power or the absence of
after-the-fact hypothesis-shopping. Practically: read past the abstract and the journal's name to
the methods section before assigning a tier. A peer-reviewed paper with a visibly sound design
is genuinely Tier 1. A peer-reviewed paper with a visible methodological weakness — call it out
explicitly and either downgrade it (Tier 3-equivalent, treated as one data point among several)
or note the specific limitation alongside the finding, the same way Constitution §1 already
requires for a lower-tier source used for lack of anything better.

## Structure

State the question as a decidable claim → search for the highest tier of evidence available
(prefer an existing systematic review/meta-analysis over assembling primary studies from
scratch, when one exists and its own methodology holds up) → screen individual studies on sample
size, design, peer-review status, and replication status before citing any of them → state
whether the evidence reflects one study, several converging studies, or a reviewed/pooled
consensus, and hedge accordingly (Constitution §13) → name heterogeneity and publication-bias
risk explicitly if a meta-analysis is central to the answer → report a state-of-the-art view at
the confidence the actual body of evidence supports, not the confidence of its most quotable
single paper.

## Anti-patterns

- Citing one study as if it settled the question, with no note that it's unreplicated or
  unconfirmed.
- Treating "peer-reviewed" as a stopping point instead of a floor — assigning Tier 1 without
  actually reading the methods section.
- Reporting a meta-analysis's pooled effect size without checking whether its own heterogeneity
  or publication-bias assessment undermines that pooled number.
- Preferring a more recent, more citable single study over an existing, methodologically sound
  systematic review that already synthesizes the field.
- Silently dropping a null or contrary study out of the synthesis because it complicates a clean
  narrative — the same file-drawer bias the literature itself gets penalized for, self-inflicted.
