"""Instagram Graph API Reels publisher (Phase 2 stub).

Phase 2 notes:
- Requires Meta App Review (`instagram_content_publish`) + `IG_USER_ID` + `IG_ACCESS_TOKEN`.
- Stage compressed MP4 (`~5-10 MB`) in Supabase public-read temp bucket `reel-staging`,
  pass the HTTPS URL to Graph API `/{ig-user-id}/media` (`media_type=REELS`),
  poll container status, publish, and delete the staged object in `if: always()`.
- Add a Day-50 Telegram reminder for 60-day long-lived token refresh.
"""

from __future__ import annotations

from src.models import ApprovedBundle


def upload_instagram_reel(public_mp4_url: str, bundle: ApprovedBundle) -> str:
    raise NotImplementedError(
        "Instagram Graph API uploader is stubbed for Phase 2 after Meta App Review. "
        "Use Telegram Reels relay in Phase 1."
    )
