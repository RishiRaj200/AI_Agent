from fastapi import FastAPI
from .routers import agent, health

app = FastAPI()
app.include_router(agent.router)
app.include_router(health.router)