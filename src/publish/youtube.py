"""YouTube Data API v3 uploader for Shorts, captions, thumbnails, and playlists."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from src.config import get_settings
from src.models import ApprovedBundle

YOUTUBE_UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
YOUTUBE_FORCE_SSL_SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"


def _build_youtube_client():
    settings = get_settings()
    if not (
        settings.youtube_client_id
        and settings.youtube_client_secret
        and settings.youtube_refresh_token
    ):
        raise RuntimeError("YouTube OAuth credentials (CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN) are not set.")

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials(
        token=None,
        refresh_token=settings.youtube_refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.youtube_client_id,
        client_secret=settings.youtube_client_secret,
        scopes=[YOUTUBE_UPLOAD_SCOPE, YOUTUBE_FORCE_SSL_SCOPE],
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _find_or_create_playlist(youtube, title: str) -> str:
    resp = youtube.playlists().list(part="snippet", mine=True, maxResults=50).execute()
    for item in resp.get("items", []):
        if item.get("snippet", {}).get("title") == title:
            return item["id"]
    created = (
        youtube.playlists()
        .insert(
            part="snippet,status",
            body={
                "snippet": {"title": title, "description": "ClipLedger-HI Hindi Coding Shorts"},
                "status": {"privacyStatus": "public"},
            },
        )
        .execute()
    )
    return created["id"]


def upload_youtube_short(
    mp4_path: Path,
    cover_png_path: Optional[Path],
    srt_path: Optional[Path],
    bundle: ApprovedBundle,
) -> str:
    """Upload MP4 Short, attach Hindi captions, custom thumbnail, and optional playlist."""
    from googleapiclient.http import MediaFileUpload

    youtube = _build_youtube_client()
    ep = bundle.episode
    title = ep.title_hi if "#shorts" in ep.title_hi.lower() else f"{ep.title_hi[:86]} #shorts"
    description = (
        f"{ep.description_summary_hi}\n\n"
        f"{ep.source_badge}\n"
        f"Source: {bundle.claim_ledger.source_url}\n"
        "#shorts #coding #hindi"
    )

    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": ep.youtube_tags[:8],
            "categoryId": "27",  # Education
            "defaultLanguage": "hi",
            "defaultAudioLanguage": "hi",
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(mp4_path), mimetype="video/mp4", resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = req.execute()
    video_id = resp["id"]

    if cover_png_path and cover_png_path.exists():
        thumb_media = MediaFileUpload(str(cover_png_path), mimetype="image/png")
        youtube.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()

    if srt_path and srt_path.exists():
        cap_media = MediaFileUpload(str(srt_path), mimetype="application/octet-stream")
        youtube.captions().insert(
            part="snippet",
            body={
                "snippet": {
                    "videoId": video_id,
                    "language": "hi",
                    "name": "Hindi (ClipLedger-HI)",
                    "isDraft": False,
                }
            },
            media_body=cap_media,
        ).execute()

    if bundle.playlist_title:
        playlist_id = _find_or_create_playlist(youtube, bundle.playlist_title)
        youtube.playlistItems().insert(
            part="snippet",
            body={
                "snippet": {
                    "playlistId": playlist_id,
                    "resourceId": {"kind": "youtube#video", "videoId": video_id},
                }
            },
        ).execute()

    return video_id
