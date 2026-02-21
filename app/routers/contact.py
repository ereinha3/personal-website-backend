from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services.email import email_service

router = APIRouter()


class ContactRequest(BaseModel):
    name: str
    email: str
    message: str


@router.post("/contact")
async def send_contact_email(request: ContactRequest):
    """Send contact form email."""
    try:
        result = await email_service.send_contact_email(
            name=request.name,
            email=request.email,
            message=request.message,
        )
        return {"success": True, "message": "Email sent successfully", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
