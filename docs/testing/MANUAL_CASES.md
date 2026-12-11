# Cross-domain manual review cases

These prompts were used during interactive development. They are **development
cases**, not independent test data or a numerical accuracy benchmark. The current
audit stores them for reproduction; it does not claim a fresh live run of all
four against every available CV. Expected checks are human review criteria.

## M-01: Gmail attachment organizer

```text
Build an n8n workflow that checks a designated Gmail label, saves PDF attachments
to Google Drive folders by sender, and records filename, sender and processing
status in Google Sheets. Prevent duplicate uploads and keep an error log.
Deliver the exported workflow and setup instructions. Do not build a website or add an LLM.
```

Check positive obligations/exclusions; cite actual automation evidence without
claiming unproven Gmail-trigger/Drive usage. Deduplication must logically precede
uploading and define duplicate identity. Verify retries, failure logs and an
end-to-end sample run are planned without double-counting. Earlier outputs exposed
an upload-before-deduplication dependency and overly exact-task matching.

## M-02: Customer CSV quality report

```text
Use Python and pandas to validate a supplied customer CSV of about 5,000 rows.
Report missing required values, duplicate customer IDs and invalid email formats.
Deliver a cleaned CSV, an HTML quality summary and a reproducible script with basic tests.
Do not train a machine-learning model or connect to a live database.
```

Check tool/work requirements and substantive outputs. Routine row count or customer
subject matter alone must not erase relevant data-cleaning evidence. Required
columns, duplicate resolution and missing/invalid-row handling require clarification;
do not silently delete data or invent the schema. Do not double-count reading the
CSV as a separate large validation implementation. Prior outputs made unverified
column/cleaning assumptions and under-credited related experience.

## M-03: Static event landing page

```text
Create a responsive one-page event landing page using HTML and CSS from supplied text and images.
Include an agenda, speaker cards and a contact section.
Ensure keyboard access, readable mobile layout and optimized image sizes.
Deliver source files and a short preview guide.
No React, backend, payment processing or deployment is required.
```

Check substantive HTML/CSS, accessibility and image requirements. A backend profile
does not automatically prove frontend delivery. A contact section does not imply a
working submission backend. Avoid duplicate charging for section markup already
included in page structure; include final responsive/keyboard/link checks. Optional
animations, forms and asset pipelines must not become commitments without review.

## M-04: Desktop application user guide

```text
Write an English user guide for an existing desktop inventory application.
Cover installation, adding an item, stock adjustments, exporting reports and five common troubleshooting questions.
Verify the steps in the supplied demo environment and include one revision.
Deliver an editable Word document. Do not change the software or add new features.
```

Check documentation/verification work separately from Word format and the included
revision round. Do not require previous experience with this exact client product
unless requested. Do not infer writing experience from programming alone. Discover
real screens/fields/errors in the demo; do not invent inventory fields or export
formats. Keep internal corrections separate from the client's feedback round.
Do not add README files or extra troubleshooting sections to the client offer
unless explicitly selected. Earlier outputs exposed these assumptions and scope additions.

## Common review record

For a new run, record the source revision, model route, profile revision, exact job,
retrieved source IDs, judgments, plan assumptions and human corrections. Use
approved profiles or synthetic data; keep personal content in ignored storage.
Review each requirement/citation and each task before judging an overall score.
Do not adjust weights, labels or profile facts to force an attractive percentage.
