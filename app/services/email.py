import httpx
from typing import Optional
from app.config import get_settings


class EmailService:
    def __init__(self):
        self.settings = get_settings()
        self._client: Optional[httpx.AsyncClient] = None

    async def get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                headers={
                    "Authorization": f"Bearer {self.settings.resend_api_key}",
                    "Content-Type": "application/json",
                },
                timeout=30.0,
            )
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    async def send_contact_email(self, name: str, email: str, message: str) -> dict:
        """Send contact form email via Resend."""
        if not self.settings.resend_api_key:
            raise Exception("RESEND_API_KEY not configured")

        client = await self.get_client()

        html_content = f"""
        <h2>New Contact Form Submission</h2>
        <p><strong>Name:</strong> {name}</p>
        <p><strong>Email:</strong> {email}</p>
        <p><strong>Message:</strong></p>
        <p>{message}</p>
        """

        payload = {
            "from": "Portfolio Contact <onboarding@resend.dev>",
            "to": ["ereinha3@gmail.com"],
            "subject": f"Portfolio Contact: {name}",
            "html": html_content,
            "reply_to": email,
        }

        response = await client.post(
            "https://api.resend.com/emails",
            json=payload,
        )

        if response.status_code >= 400:
            raise Exception(f"Resend API error: {response.text}")

        return response.json()


email_service = EmailService()
