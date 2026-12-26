"""Every step of the tables of a Deck file, in the order it is taken. A later piece of work adds its step by writing a file in
`store/migration_steps/` and one line here; a file already made takes the new step the next time it is opened.
Used by `store/deck_database.py`.
"""
from __future__ import annotations

from backend.deck.store.migration_steps import (
    step_001_core, step_002_pending_notices, step_003_calendar, step_004_request_text, step_005_next_step,
    step_006_hidden, step_007_proposals, step_008_proposal_words, step_009_tier_close, step_010_pct, step_011_calendar_body,
    step_012_work_path, step_013_push_marks, step_014_question_due, step_015_milestone, step_016_done_check,
    step_017_question_form, step_018_why_and_end, step_019_status_and_dates,
    step_020_overview, step_021_questions, step_022_views, step_023_view_levels, step_024_label_list,
    step_025_review,
)
from backend.deck.store.migrations import Migration

MIGRATIONS: tuple[Migration, ...] = (
    step_001_core.STEP,
    step_002_pending_notices.STEP,
    step_003_calendar.STEP,
    step_004_request_text.STEP,
    step_005_next_step.STEP,
    step_006_hidden.STEP,
    step_007_proposals.STEP,
    step_008_proposal_words.STEP,
    step_009_tier_close.STEP,
    step_010_pct.STEP,
    step_011_calendar_body.STEP,
    step_012_work_path.STEP,
    step_013_push_marks.STEP,
    step_014_question_due.STEP,
    step_015_milestone.STEP,
    step_016_done_check.STEP,
    step_017_question_form.STEP,
    step_018_why_and_end.STEP,
    step_019_status_and_dates.STEP,
    step_020_overview.STEP,
    step_021_questions.STEP,
    step_022_views.STEP,
    step_023_view_levels.STEP,
    step_024_label_list.STEP,
    step_025_review.STEP,
)
