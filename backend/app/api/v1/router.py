"""Aggregates all API v1 routers."""

from fastapi import APIRouter

from app.api.v1 import admin, admin_ops, auth, contact, health, linkedin, newsletter, ngo, opportunities, taxonomy

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(contact.router)
api_router.include_router(taxonomy.router)
api_router.include_router(opportunities.router)
api_router.include_router(newsletter.router)
api_router.include_router(ngo.router)
api_router.include_router(admin.router)
api_router.include_router(admin_ops.router)
api_router.include_router(linkedin.router)
