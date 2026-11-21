# Human Review UX v2 — Teach IDEOGEN

## Purpose and entry

Video Intelligence → Review → **Teach IDEOGEN**.
The existing `#video-intelligence/review?mode=observations` route remains readable.
Short approvals retain their existing workflow and stored verdicts.

The page explains that these are existing professional reference videos which
IDEOGEN already analyzed. The user checks the editing observations; no new
video generation, training, analysis or style activation happens here.

## Design direction and skills

The subject is a professional reference video, the audience is a creator checking
IDEOGEN's understanding, and the page has one job: make one review decision.
The signature is a highlighted time range connected to a large player and one
plain-language detection. Neutral surfaces, charcoal type, existing body font,
restrained purple selection/focus, and spacing establish hierarchy. Cards are
limited to the video and the initial identity prompt; the question is unboxed.

Applied installed skills: frontend-design, implement-apple-web-ui,
review-hig-compliance, ui-ux-pro-max and narrow Graphify tracing. No installed
`implement-design` skill was found; the frontend and Apple implementation skills
provided the equivalent implementation guidance. No dependencies were installed.

## Guided interaction

1. Show the real queue and overall complete/in-progress/waiting/confirmed counts.
2. Open a Double Coverage reference. Ask for a reviewer name once, unless already
   remembered locally. The video remains visible during this step.
3. Present one detection: Frame → Captions → Headline/text → Motion → B-roll →
   Music → Sound effects → Source edits. Missing categories are skipped.
4. Seek automatically to its timestamp, show the selected range and offer playback.
5. Yes/Can't tell save immediately. Almost/No first reveal corrections. Timing and
   notes are optional disclosures; neither is required to give a judgment.
6. After a successful save, show a quiet Saved message and advance to the next
   unchecked observation, preserving the video element and reviewer identity.
7. Allow category jumps, next observation, video switching, previous/next video,
   skip, and an advanced All detections list.
8. Completion distinguishes confirmed evidence from observations needing
   clarification. It never declares an entire style validated.

Reviewer identity uses the existing local name key plus session storage, with an
in-memory fallback if storage is unavailable. It can be changed from the header.
Keyboard navigation remains native; number-key auto-submit shortcuts were not added.

## Contracts and safety

| Visible answer | Existing stored verdict |
|---|---|
| Yes | CORRECT |
| Almost | PARTIAL |
| No | INCORRECT |
| Can't tell | UNVERIFIABLE |

The POST endpoint and append-only review contract are unchanged. The baseline ID,
exact observation ID and prediction hash are sent with every explicit judgment.
Corrections use the existing corrected label/timing/notes fields and remain
separate from original predictions. No batch approval or inferred positive label.

The only backend addition is GET
`/api/video-intelligence/learning/calibration/teaching`, a read-only queue-progress
projection. It counts reviews only when baseline, observation and prediction hash
match. It does not invoke detectors, change learning rules, or persist records.

Queue data loads once; full reference detail loads only on opening that reference
and is cached for subsequent in-page visits. Saving updates the local projection
from the actual response; it does not reload the player or refetch all references.
Failed saves retain the current observation and require an explicit retry.

## The current 12 videos

Nine Double Coverage references plus one each from Anton, Boxer and Lacy. These
are selected calibration/reference examples, not an inference that all creators
share one editing style. The population breakdown is in About these reference
videos. The real first Double Coverage reference has 68 observations; counts are
not reduced to make the interface appear simpler.

At validation: 12 waiting, zero complete, zero in progress and zero confirmed
observations. Tests submitted **zero real reviews**. All save testing used
intercepted fixture responses, including the completion screenshot.

## HIG / UX review after implementation

Reviewed actual browser screenshots at 1920, 1440, 1024 and 390 pixels wide.

| Priority / area | Issue found | Fix applied |
|---|---|---|
| P1 hierarchy | Introduction pushed decisions too low on laptop screens | Compact intro/status spacing and bounded player height; tablet header uses two clear columns |
| P2 hierarchy | Technical dashboard and modality filtering hid the task | One detection/question; categories below; internals only in Why/Technical details |
| P2 hierarchy | Corrections looked like another large form | Optional timing and notes collapsed; correction choice and Save are primary |
| P2 hierarchy | Repeated Play labels competed | One primary playback action; time strip is a quiet selected-moment label |
| P1 accessibility | Reviewed/wrong/uncertain states shared a checkmark | Distinct symbols and plain status text; no color-only meaning |
| P2 accessibility | Identity/correction dismissal lost keyboard context | Return focus to detection heading; visible focus on controls; screen-reader Saved feedback |
| P2 accessibility | Secondary entry links lacked consistent touch height | 44px minimum review-mode links and action targets; decisions 48–52px |
| P1 mobile | Existing icon rail narrowed the review excessively | Rail reduced with 44px icon targets; full single-column video then question |
| P1 mobile | Advanced menu covered its close trigger | In-flow expansion on mobile, bounded list height and width |
| P2 states | Blank loading/error areas and no clear recovery | Structural skeleton, retryable errors, useful empty state, no automatic retry |

Measured text contrast ratios: secondary 5.61:1, primary 15.02:1, accent 6.12:1,
primary button 16.07:1, errors 6.28:1. Disabled controls are excluded from this
contrast claim. Keyboard focus and practical target heights were checked in the
browser. Reduced motion disables transitions/animations; playback is user-controlled.

The design review finds the task and primary action clear in the final screen.
This is a design/heuristic assessment, not a measured five-second comprehension
study or an accessibility certification.

## Verification and artifacts

`artifacts/human_review_ux_v2/`:

- `review_start.png`, `layout_review.png`, `caption_review.png`, `correction.png`
- `reference_complete.png` — isolated four-observation fixture, not actual reviews
- `layout_1920.png`, `layout_1024.png`, `mobile.png`, `mobile_decisions.png`
- `loading.png`, `error.png`, `empty.png`
- Browser/state verification, contrast results, protected evidence hashes and test/build logs.

Focused checks: 20 backend tests, 10 frontend logic/routing tests, real-queue
browser checks and isolated submit/failure/loading/empty fixtures. Production
frontend build passes; existing large-bundle warning remains. Browser checks cover
playback, seek, automatic order, category jumping, identity persistence, save
mapping, advance, corrections, completion, Back/Forward, reload, focus and mobile
overflow. API writes unrelated to the review were also blocked during browser
validation (the existing application's Instagram sync attempt).

Sixty-five protected Analyzer/registry/review/profile files remained byte-identical.
No real labels were written, no learned style activated, and no analysis reran.

## Remaining limits

- No first-time user comprehension study or physical-device screen-reader audit.
- Long references can contain many genuine detections; no observations were
  silently merged, removed or approved to shorten the queue.
- Source KEEP/REMOVE/MOVE verification still needs original-source evidence;
  the interface explains that the edited video alone is insufficient.
- Concurrent reviews from another browser appear after reload; there is no new
  cross-session live subscription.
- Existing advanced observation tools remain available in Learning/reference
  inspectors. The normal Review entry now uses Teach IDEOGEN.
