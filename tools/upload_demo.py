# -*- coding: utf-8 -*-
"""
Hackia Daily Publisher - complete YouTube upload script
=======================================================

This is the full upload step used by Hackia Daily Publisher, an internal tool
that uploads the owner's own videos to the owner's own YouTube channel
(Hackia Daily). It is the only place where the tool calls YouTube API Services.

What it does
  1. Loads the OAuth 2.0 token that the channel owner authorized once on
     their own Google account (scope: youtube.upload only).
  2. Refreshes the access token if needed.
  3. Calls videos.insert with a resumable upload: video file, title,
     description, tags, category and privacy status.
  4. Prints the URL of the new video.

What it does NOT do
  - No other YouTube API endpoint is called (no search, no read, no analytics).
  - No data from other users or channels is read, stored or shared.
  - The token is never printed or logged.

Usage
  python tools/upload_demo.py VIDEO.mp4 --title "..." [--description "..."]
                              [--tags "ai,productivity"] [--privacy public]

The token comes from the YT_TOKEN_JSON environment variable (a GitHub
Actions secret in production) or from config/token.json on the owner's
computer. It is created by tools/get_youtube_token.py.
"""
import argparse
import json
import os
import sys

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN_FILE = os.path.join(ROOT, "config", "token.json")
CATEGORY_EDUCATION = "27"


def load_credentials():
    """Load the owner's OAuth token and refresh it if it has expired."""
    raw = os.environ.get("YT_TOKEN_JSON", "").strip()
    if raw:
        info = json.loads(raw)
    elif os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, encoding="utf-8") as f:
            info = json.load(f)
    else:
        sys.exit("No token found. Run tools/get_youtube_token.py first.")
    creds = Credentials.from_authorized_user_info(info, SCOPES)
    if not creds.valid:
        creds.refresh(Request())
    return creds


def upload(path, title, description, tags, privacy):
    """Upload one video with videos.insert (resumable) and return its ID."""
    youtube = build("youtube", "v3", credentials=load_credentials(),
                    cache_discovery=False)
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:4900],
            "tags": tags[:30],
            "categoryId": CATEGORY_EDUCATION,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(path, mimetype="video/mp4",
                            chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body,
                                      media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Uploaded {int(status.progress() * 100)}%")
    return response["id"]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("video", help="path to the .mp4 file")
    parser.add_argument("--title", required=True)
    parser.add_argument("--description", default="")
    parser.add_argument("--tags", default="", help="comma-separated")
    parser.add_argument("--privacy", default="public",
                        choices=["public", "unlisted", "private"])
    args = parser.parse_args()

    if not os.path.isfile(args.video):
        sys.exit(f"File not found: {args.video}")
    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    try:
        video_id = upload(args.video, args.title, args.description, tags,
                          args.privacy)
    except HttpError as e:
        sys.exit(f"YouTube API error {e.resp.status}: {e.reason}")
    print(f"Done: https://youtu.be/{video_id} ({args.privacy})")


if __name__ == "__main__":
    main()
