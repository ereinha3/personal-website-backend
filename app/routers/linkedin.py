from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services.linkedin import linkedin_service
from app.config import get_settings

router = APIRouter()


class ContactRequest(BaseModel):
    name: str
    email: str
    message: str


@router.get("/profile")
async def get_linkedin_profile():
    """Get LinkedIn profile summary."""
    try:
        profile = await linkedin_service.get_profile_summary()
        return profile
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LinkedIn error: {str(e)}")
