"""Every table in one import, so Alembic and the tests see the same schema."""

import questbank.ai
import questbank.google.models
import questbank.helpers.cooking.models
import questbank.helpers.gym.models
import questbank.helpers.internships.models
import questbank.helpers.suggestions
import questbank.identity.login_limiter
import questbank.identity.models
import questbank.jobs.queue
import questbank.ledger.models
import questbank.ledger.unlock
import questbank.quests.models
import questbank.reminders.models
import questbank.screen_time.service
import questbank.social.models
import questbank.verification.appeals
import questbank.verification.models  # noqa: F401
