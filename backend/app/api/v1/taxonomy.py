"""Categories, sectors, and organisations public endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.taxonomy import CategoryRead, OrganisationRead, SectorRead
from app.services.opportunity_service import (
    get_category_by_slug,
    list_categories_with_counts,
    list_organisations_with_counts,
    list_sectors_with_counts,
)

router = APIRouter(tags=["Taxonomy"])


@router.get("/categories", response_model=list[CategoryRead])
def list_categories(db: Session = Depends(get_db)) -> list[CategoryRead]:
    return list_categories_with_counts(db)


@router.get("/categories/{slug}", response_model=CategoryRead)
def get_category(slug: str, db: Session = Depends(get_db)) -> CategoryRead:
    category = get_category_by_slug(db, slug)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found.")
    return category


@router.get("/sectors", response_model=list[SectorRead])
def list_sectors(db: Session = Depends(get_db)) -> list[SectorRead]:
    return list_sectors_with_counts(db)


@router.get("/organisations", response_model=list[OrganisationRead])
def list_organisations(db: Session = Depends(get_db)) -> list[OrganisationRead]:
    return list_organisations_with_counts(db)
