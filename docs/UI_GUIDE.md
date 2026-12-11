# User interface and acceptance walkthrough

The product uses separate stages rather than stacking all generated output on a
single page. Model names, provider selectors, sample modes and developer setup
messages are not user choices in the normal workflow.

## Navigation and profile

The sidebar exposes **Opportunity workspace**, **My profile** and
**Saved opportunities** as individual buttons, plus identity and sign-out.
My profile opens on saved profile details. **Update profile** opens **Upload CV**,
**Profile details** and **Project evidence** tabs; **Back to profile** returns to
the display view. The evidence preparation control follows the editor tabs.

CV upload supports text-based PDF or UTF-8 TXT, up to 5 MB and 20 PDF pages.
The user reviews extracted text, selects **Extract profile**, then reviews fields
and projects before saving. Unsupported/scanned PDFs need external OCR. The raw
file is not saved. Manual skills and project edits remain available. Prepare the
profile for matching again after saved changes.

## Opportunity stages

| Stage | What the user sees | Decision/control |
| --- | --- | --- |
| Intake | Job description form | Analyze job |
| Analysis | Scope summary, complexity when available, client budget/deadline, deliverables, suggested file tree, source-linked requirements and questions | Review scope, then Check my fit |
| Matching | Direct/related evidence coverage, requirement statuses and expandable citations/gaps | Review private readiness, then estimate |
| Estimation | Effort, duration, optional price and delivery plan; expandable calculations/rationales/editor | Select availability, contingency and optional rate; save revisions |
| Proposal: Prepare proposal | Client-facing scope, identity, quote, milestones and terms | Review the offered work and generate a draft |
| Proposal: Review & export | Editable technical/financial copy, private reviewer feedback and exports after approval | Save edits, rerun review if needed and explicitly approve |

Reviewer is a logical agent inside Proposal, not a fifth navigation tab. The
matching weights are internal scope decisions, not selectors the freelancer must
configure. Suggested file paths are a proposal for organizing client deliverables;
the application does not generate those project files on disk.

## Meaning of the results

An evidence percentage measures documented coverage of requirements. Missing
documentation is not proof of inability, and a high score does not override an
unverified critical requirement. Complexity is a provisional scope judgment, not
a skill grade. Estimates are editable ranges, not a deadline guarantee. The
freelancer may proceed to proposal preparation after their own review even with
low evidence coverage.

Private matching results and reviewer notes do not belong in client exports.
Financial amounts come from the selected quote/milestones; payment timing or a
deposit is not invented. The current UI offers milestone pricing only.

## Saved work and refresh

Opening a completed stage or saved opportunity reuses accepted results without
rerunning inference. A changed profile/job can make the workflow stale; a revised
estimate makes an older proposal stale. Editing proposal content or terms invalidates
the previous reviewer report. Old records retain their original policy versions.

A valid session restores the saved page/stage/run on browser reload, within the
server's session expiry. Unsaved forms and unapproved CV drafts are not autosaved.
Sign-out revokes the current session when the server is reachable.

## Manual acceptance checklist

Use a synthetic account/profile or explicitly approved demo data. These checks
are instructions to perform, not a claim that every item was freshly checked
in every browser in the current audit.

- Sign in with two accounts and confirm each sees its own profile and saved work.
- Open My profile, choose Update profile, return, and confirm saved fields persist.
- Review a CV draft before saving; change the source and confirm stale extraction
  cannot be approved as if it belonged to the new text.
- Prepare the evidence index, change the profile and verify matching requires refresh.
- Analyze one job and inspect requirements, exclusions and optional file suggestions.
- Complete matching and inspect a quoted source rather than only the percentage.
- Save an estimate, adjust a task and confirm totals/versions update consistently.
- Generate a proposal, inspect reviewer feedback, edit/save and rerun the review.
- Approve the current saved version and open all intended Word/PDF exports.
- Reload and confirm saved stage recovery; sign out and verify protected pages
  require authentication.

For a presentation sequence and a saved-result fallback, use [DEMO_AR.md](../DEMO_AR.md).
