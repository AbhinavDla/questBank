from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from questbank.calendars.router import router as calendar_router
from questbank.error_handlers import install as install_error_handlers
from questbank.google.router import router as google_router
from questbank.health import router as health_router
from questbank.helpers.cooking.router import router as cooking_router
from questbank.helpers.gym.router import router as gym_router
from questbank.helpers.internships.router import router as internships_router
from questbank.helpers.router import router as helpers_router
from questbank.identity.router import router as identity_router
from questbank.ledger.router import router as ledger_router
from questbank.observability import RequestIdMiddleware, configure_logging
from questbank.privacy.router import router as privacy_router
from questbank.profile import router as profile_router
from questbank.quests.progress_router import router as progress_router
from questbank.quests.router import router as quests_router
from questbank.reminders.router import router as reminders_router
from questbank.screen_time.router import router as screen_time_router
from questbank.security_headers import security_middleware
from questbank.settings import get_settings
from questbank.social.router import router as social_router
from questbank.verification.router import router as verification_router

configure_logging()
app = FastAPI(title="QuestBank")
install_error_handlers(app)
app.middleware("http")(security_middleware(set(get_settings().web_origins)))
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().web_origins,  # exact origins, never "*"
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Idempotency-Key"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(RequestIdMiddleware)  # added last, so it is outermost
app.include_router(identity_router)
app.include_router(quests_router)
app.include_router(ledger_router)
app.include_router(profile_router)
app.include_router(progress_router)
app.include_router(verification_router)
app.include_router(screen_time_router)
app.include_router(calendar_router)
app.include_router(google_router)
app.include_router(helpers_router)
app.include_router(gym_router)
app.include_router(internships_router)
app.include_router(cooking_router)
app.include_router(social_router)
app.include_router(reminders_router)
app.include_router(privacy_router)
app.include_router(health_router)
