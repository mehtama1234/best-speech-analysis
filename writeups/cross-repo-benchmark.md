# Cross-Repo Benchmark & Validation Readiness Report

- **Generated at (UTC):** `2026-12-22T20:35:19+00:00`
- **Overall status:** `passed` (`passed=True`)
- **Epistemic status:** `provisional` (`0/18` communication jobs promoted)
- **Claim boundary:** Provisional 12-gate cross-repo benchmark verifying 100% verbatim quote integrity across evidence excerpts, 8 primary-source masterclasses, cross-arena move-transition examples (585 transcripts, 18 corpora, 6 arenas, valid Markov matrices), the 4-domain everyday high-stakes pack (analysis/everyday-domains-pack.json), the 4-domain applied high-stakes pack (analysis/applied-domains-pack.json, site/domains.html with 8 inline SVGs, and site/roleplay.html), and the Company & Executive Communication Atlas (analysis/company-communication-atlas.json with >=10 provisional companies & 100% exact-literal disk-verified quotes, site/companies.html with >=2 inline SVGs), 18-corpus / 6-arena balance, schema 2.6 / SW v18 + Studio modules (red-team-coach.js, mastery-tracker.js, teleprompter-coach.js) + offline workbook.html + domains.html + roleplay.html + companies.html lockstep, prosody-timing-atlas.json (505 timestamped transcripts, 4 provisional arenas, zero fake confidence/charisma scores), and 0/18 promoted communication jobs across best-speech-analysis and speaking-humor-and-communication-concepts-research. Descriptive readiness gate only until human reviewer, learner pilot, and blinded listener outcome gates close.

## 12 Fail-Closed Benchmark Gates

| Gate | Status | Errors |
|---|---|---|
| `repo2_self_contained` | PASS | 0 |
| `cross_repo_contracts` | PASS | 0 |
| `verbatim_quote_integrity` | PASS | 0 |
| `arena_and_corpus_balance` | PASS | 0 |
| `epistemic_guardrail` | PASS | 0 |
| `masterclass_verbatim_integrity` | PASS | 0 |
| `schema_26_sw_v18_lockstep` | PASS | 0 |
| `prosody_timing_atlas` | PASS | 0 |
| `transition_escalation_atlas` | PASS | 0 |
| `everyday_domains_pack` | PASS | 0 |
| `applied_domains_pack` | PASS | 0 |
| `company_communication_atlas` | PASS | 0 |

## Key Metrics

| Metric | Observed | Threshold / Target |
|---|---|---|
| Total indexed excerpts | 335 | >= 300 |
| Disk-verified verbatim excerpts | 335/335 (100.00%) | 100.00% (1.0) |
| Primary-source masterclasses | 8/8 | 8 (2 per portal, Senate `shrg`) |
| Disk-verified masterclass beats | 56/56 (100.00%) | 100.00% (1.0) |
| Studio schema & SW lockstep | schema `2.6` / `speaking-practice-studio-v18` (`red-team-coach.js`, `mastery-tracker.js`, `teleprompter-coach.js`; `workbook.html` present; `domains.html` present, 8 SVGs; `roleplay.html` present; `companies.html` present, 2 SVGs) | schema `2.6` / `speaking-practice-studio-v18` |
| Prosody & turn-timing atlas | 505 (25 Oyez + 480 YouTube), 4/4 arenas, 0 fake score keys | >= 505 (25 + 480), 4/4 arenas, 0 fake keys |
| Move-transition & escalation atlas | 585 transcripts, 18/18 corpora, 6/6 arenas, 12/12 Markov rows, 54/54 verified examples (100.00%) | 585 transcripts, 18/18 corpora, 6/6 arenas, 100.00% verified |
| Everyday high-stakes domains pack | 4/4 domains, 16 techniques, 16/16 verified quotes (100.00%), 8 SVGs, 0 fake score keys | 4 domains, 16 techniques, 100.00% verified, >=8 SVGs, 0 fake keys |
| Applied high-stakes domains pack & roleplay | 4/4 domains, 16 techniques, 16/16 verified quotes (100.00%), 8 SVGs, `roleplay.html` present, 0 fake score keys | 4 domains, 16 techniques, 100.00% verified, >=8 SVGs, roleplay.html present, 0 fake keys |
| Company & executive communication atlas | 12 companies, 7 themes, 36/36 exact-literal verified quotes (100.00%), `companies.html` present (2 SVGs), 0 fake score keys | >=10 companies, 100.00% exact-literal verified, >=2 SVGs, 0 fake keys |
| Primary portal excerpts | 130 | >= 60 |
| YouTube excerpts | 205 | >= 100 |
| Canonical corpora covered | 18/18 | 18/18 |
| Canonical arenas covered | 6/6 | 6/6 (each >= 10) |
| Maximum single-arena share | 32.24% | <= 50.00% |
| Repo 1 disk inventory | 585 (480 YouTube + 105 primary) | 585 (480 + 105) |
| Promoted communication jobs | 0/18 | 0/18 (strict provisional) |

## Arena Distribution

| Arena | Excerpts | Share |
|---|---|---|
| `courtroom_cross_exam` | 35 | 10.45% |
| `congressional_hearing` | 35 | 10.45% |
| `formal_debate` | 30 | 8.96% |
| `motivational_keynote` | 65 | 19.40% |
| `executive_qa` | 108 | 32.24% |
| `standup_storytelling` | 62 | 18.51% |

## Corpus Distribution (18 Canonical Corpora)

| Corpus | Excerpts |
|---|---|
| `oyez-scotus` | 35 |
| `govinfo-congress` | 35 |
| `millercenter-speeches` | 30 |
| `cpd-debates` | 30 |
| `alexander-lyon-wave-1` | 15 |
| `ali-siddiq-wave-2` | 20 |
| `andrew-tarvin-wave-1` | 12 |
| `chad-littlefield-wave-1` | 15 |
| `charisma-on-command-wave-1` | 15 |
| `dry-bar-comedy-wave-2-starter` | 15 |
| `jefferson-fisher-wave-1` | 18 |
| `matthew-dicks-wave-1` | 12 |
| `stand-up-studios-wave-3-starter` | 3 |
| `ted-wave-2-starter` | 20 |
| `think-fast-talk-smart-wave-1` | 15 |
| `toastmasters-wave-1` | 15 |
| `ultraspeaking-wave-1` | 15 |
| `vinh-giang-wave-1` | 15 |

## Verification Commands

```bash
python3 scripts/run_cross_repo_benchmark.py --require-sibling
SPEAKING_ATLAS_REPO=/nonexistent python3 scripts/run_cross_repo_benchmark.py
python3 scripts/validate_cross_repo_contracts.py
```
