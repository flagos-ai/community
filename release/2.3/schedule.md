# FlagOS 2.3 Release Schedule

[English](schedule.md) | [中文](schedule_CN.md)

> Authoritative schedule for the FlagOS 2.3 release cycle. Date changes are made via PR to this file.
> Milestone: [FlagOS 2.3](https://github.com/flagos-ai/community/milestone/3) · Live FEP progress: [🚩 Release Tracker](../../fep/README.md#-release-tracker)

## Timeline

All dates are in **2026, Beijing time (UTC+8)**. A single RC branch is used for the three-week validation window starting December 7.

| Date | Event | What it means |
|------|-------|---------------|
| **2026-10-30** | **FEP Submission Deadline** | Submit proposals ready for review, with an Owner, scope, dependencies, implementation approach and acceptance plan. The two-week review period starts. |
| **2026-11-13** | **Review Complete — Release Scope Confirmed** | Complete FEP reviews and merges, confirm delivery boundaries and responsibilities, and establish the 2.3 delivery plan. FEPs targeting 2.3 must be merged by this date. |
| **2026-12-07** | **Feature Freeze — RC Testing Starts** | Implementation code is merged, and artifacts and test plans are available. Each participating module cuts its RC branch once from the primary branch and creates the corresponding tag; tag, manifest and package metadata versions agree. Every FEP tracking issue carries an executable Test Plan (commands, environment and expected results). The RM runs `vcs import` and full-module builds from the RC manifest to start integration validation. |
| **2026-12-25** | **Testing Ends — Code Lock** | Complete multi-chip integration, performance validation and issue resolution. Lock versions and the manifest, with acceptance evidence tied to the locked versions. Only RM-approved hotfixes that pass revalidation are allowed afterward. |
| **2026-12-28** | **Go / No-Go — Release Decision** | At the 48-hour gate before GA, the RM submits a written report based on the locked versions and acceptance evidence as a milestone issue. The TSC decides whether to release. Any release-scope changes are confirmed at this gate. |
| **2026-12-30** | **GA — General Availability** | Publish validated artifacts with documentation and known issues ready, completing the 2.3 delivery. The GA manifest accepts `existing-tag` sources only; update FEP status based on acceptance results. |

## Testing and Fixes on the RC Branch

| Period | Work |
|--------|------|
| **October 30–November 13** | Two weeks of review to confirm release scope and responsibilities. |
| **November 13–December 7** | Implementation and test preparation, with continuous self-testing and CI during development. |
| **December 7–25** | Multi-chip integration, performance validation and issue resolution on the same RC branch, repeating the test → fix → retest cycle. |

- **Cut the RC branch once on Monday, December 7.** Publish subsequent revisions such as `.post1` and `.post2` from that branch; do not cut a new RC branch each week.
- Fixes land on the RC branch and merge back to the primary branch (`main` / `master`), where development of the next release continues.
- Keep tags, manifests and package metadata consistent for each revision, and tie retest records to the versions tested.
- After the December 25 code lock, hotfixes require RM approval and revalidation. Update the locked versions, manifest and corresponding acceptance evidence.

## Freeze rules

- **Release admission**: submit a proposal ready for review by October 30 and merge it with the `target/2.3` label by November 13 to enter the 2.3 delivery plan ([FEP lifecycle](../../fep/README.md#fep-lifecycle)).
- **Feature Freeze**: complete implementation merges, artifacts and test preparation by December 7. After the freeze, only acceptance testing, bug fixes, tuning and FEP documentation updates are allowed; no new 2.3 feature code is admitted.
- **Not ready at a gate**: mark the FEP `Deferred` and move its tracking issue to the next milestone. The Release Manager changes the `target/2.3` label.
- **Tag gate**: tags, manifests and package metadata versions must agree at RC testing start and for subsequent revisions. The GA manifest accepts `existing-tag` release sources only.
- **Exception channel**: security patches, critical bug fixes and CI blockers may use the `[URGENT]` fast-track channel defined in the [FEP Review Guide](../../fep/REVIEW_GUIDE.md#7-urgent-fep-channel), subject to TSC approval.
- **Acceptance**: `Implemented` requires an executable Test Plan covering multi-chip scenarios, passed during the testing window, with evidence recorded on the tracking issue. FEPs with partially incomplete acceptance keep Status `Implementable`, with a separate acceptance issue on the milestone. At GA, the RM records an acceptance verdict on every tracking issue and closes the milestone.

## Roles

- **FEP Owners**: submit proposals ready for review by October 30 and complete review and merge by November 13. Have implementation merged, artifacts available and Test Plans ready by December 7. Drive fixes, retesting and evidence collection during validation.
- **Release Manager**: maintains the 2.3 test matrix in the release tracking issue, finalizes it and starts RC validation on December 7, and enforces the tag gate. Locks versions and the manifest on December 25, approves hotfixes and confirms revalidation, submits the Go / No-Go report on December 28, and records acceptance verdicts and closes the milestone at GA.
- **SIG Approvers / TSC**: complete FEP reviews and confirm release scope during the review period. The TSC makes the release decision in the Go / No-Go report issue.
