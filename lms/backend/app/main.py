from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.admin import router as admin_router
from app.analytics import EventContextMiddleware
from app.analytics import router as events_router
from app.growth import public_router as growth_public_router
from app.growth import router as growth_router
from app.likes import router as likes_router
from app.seo import router as seo_router
from app.catalogue import me_router as syllabus_router
from app.catalogue import router as catalogue_router
from app.courses import router as courses_router
from app.emailer import email_enabled
from app.feedback import admin_router as feedback_admin_router
from app.feedback import router as feedback_router
from app.certificates import router as certificates_router
from app.live import admin_router as live_admin_router
from app.live import router as live_router
from app.progress import router as progress_router
from app.quizzes import all_router as all_quizzes_router
from app.quizzes import me_router as my_attempts_router
from app.quizzes import router as quizzes_router
from app.models import User
from app.schemas import UserCreate, UserRead, UserUpdate
from app.users import auth_backend, current_active_user, fastapi_users, google_backend, google_client

app = FastAPI(title="LearnWithSateesh LMS API")
app.add_middleware(EventContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api = APIRouter(prefix="/api")


@api.get("/health")
async def health():
    return {"status": "ok"}


api.include_router(fastapi_users.get_auth_router(auth_backend), prefix="/auth", tags=["auth"])
api.include_router(fastapi_users.get_register_router(UserRead, UserCreate), prefix="/auth", tags=["auth"])
api.include_router(fastapi_users.get_reset_password_router(), prefix="/auth", tags=["auth"])
api.include_router(fastapi_users.get_verify_router(UserRead), prefix="/auth", tags=["auth"])
api.include_router(fastapi_users.get_users_router(UserRead, UserUpdate), prefix="/users", tags=["users"])

if settings.google_client_id:
    api.include_router(
        fastapi_users.get_oauth_router(
            google_client,
            google_backend,
            settings.secret,
            redirect_url=f"{settings.public_url}/api/auth/google/callback",
            associate_by_email=True,
            is_verified_by_default=True,  # Google has already verified the email
        ),
        prefix="/auth/google",
        tags=["auth"],
    )


api.include_router(catalogue_router)
api.include_router(syllabus_router)
api.include_router(courses_router)
api.include_router(progress_router)
api.include_router(certificates_router)
api.include_router(quizzes_router)
api.include_router(all_quizzes_router)
api.include_router(my_attempts_router)
api.include_router(admin_router)
api.include_router(live_router)
api.include_router(live_admin_router)
api.include_router(feedback_router)
api.include_router(feedback_admin_router)
api.include_router(events_router)
api.include_router(likes_router)
api.include_router(growth_router)
api.include_router(growth_public_router)
api.include_router(seo_router)  # /api/share/..., /api/sitemap.xml, /api/robots.txt


@api.get("/me", response_model=UserRead)
async def me(user: User = Depends(current_active_user)):
    return user


@api.get("/auth/providers")
async def providers():
    # "email": real email can be sent, so password reset / verification links will actually arrive.
    return {"google": bool(settings.google_client_id), "email": email_enabled()}


app.include_router(api)
app.include_router(seo_router)  # /share/..., /sitemap.xml, /robots.txt (served at the root when nginx proxies them)
