import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.carpool.credits import router as carpool_credits_router
from app.carpool.entry import router as carpool_entry_router
from app.carpool.expense_router import router as carpool_expense_router
from app.carpool.fairness_report import router as fairness_report_router
from app.carpool.router import group_router as carpool_group_router
from app.carpool.router import router as carpool_router
from app.carpool.trip_router import router as carpool_trip_router
from app.db import close_pool, open_pool
from app.expenses.creation_router import router as creation_router
from app.expenses.deletion_router import router as expense_deletion_router
from app.expenses.editing_router import router as expense_editing_router
from app.expenses.router import router as expenses_router
from app.group.router import router as group_router
from app.notes.router import router as notes_router
from app.users import router as users_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    open_pool()
    yield
    close_pool()


app = FastAPI(title="SplitMate API", lifespan=lifespan)

# The frontend runs in the browser on a different origin
# (http://localhost:5173) to the API (http://localhost:8000), so the
# browser needs an explicit CORS allow-list. CORS_ORIGINS is a
# comma-separated list read from the environment (see .env.example).
origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(notes_router)
app.include_router(expenses_router)
app.include_router(creation_router)
app.include_router(expense_deletion_router)
app.include_router(expense_editing_router)
app.include_router(users_router)
app.include_router(group_router)
app.include_router(carpool_router)
app.include_router(carpool_group_router)
app.include_router(carpool_trip_router)
app.include_router(carpool_entry_router)
app.include_router(carpool_expense_router)
app.include_router(carpool_credits_router)
app.include_router(fairness_report_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
