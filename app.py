import base64
import io
import os
import re
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

load_dotenv()
app = Flask(__name__, static_folder="public/static", static_url_path="/static")
app.config["TEMPLATES_AUTO_RELOAD"] = True
YOUTUBE_API = "https://www.googleapis.com/youtube/v3"


def parse_playlist_id(value):
    value = (value or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{10,100}", value):
        return value
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or parsed.hostname not in (
        "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
        "youtu.be",
    ):
        raise ValueError("Paste a valid YouTube playlist link.")
    playlist_id = parse_qs(parsed.query).get("list", [None])[0]
    if not playlist_id:
        raise ValueError("That link does not include a playlist ID. Copy the playlist URL from YouTube.")
    return playlist_id


def youtube_get(resource, params, api_key):
    response = requests.get(
        f"{YOUTUBE_API}/{resource}",
        params={**params, "key": api_key},
        timeout=20,
    )
    try:
        data = response.json()
    except ValueError:
        data = {}
    if not response.ok:
        reason = data.get("error", {}).get("errors", [{}])[0].get("reason", "")
        message = data.get("error", {}).get("message", "YouTube could not load this playlist.")
        if reason in ("keyInvalid", "accessNotConfigured", "forbidden"):
            message = "The YouTube API key is invalid or does not have YouTube Data API v3 enabled. Check your .env file and Google Cloud project."
        elif response.status_code == 404:
            message = "Playlist not found. Check the link and make sure the playlist is public or unlisted."
        raise RuntimeError(message)
    return data


def iso_duration_seconds(value):
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    if not match:
        return 0
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def format_duration(seconds):
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def get_playlist(playlist_id, api_key):
    details = youtube_get(
        "playlists", {"part": "snippet,contentDetails", "id": playlist_id}, api_key
    ).get("items", [])
    if not details:
        raise RuntimeError("Playlist not found. Check the link and make sure the playlist is public or unlisted.")
    playlist = details[0]
    items, token = [], None
    while True:
        page = youtube_get(
            "playlistItems",
            {"part": "snippet,contentDetails", "playlistId": playlist_id, "maxResults": 50, **({"pageToken": token} if token else {})},
            api_key,
        )
        items.extend(page.get("items", []))
        token = page.get("nextPageToken")
        if not token:
            break

    video_ids = [item.get("contentDetails", {}).get("videoId") for item in items]
    video_ids = [video_id for video_id in video_ids if video_id]
    durations = {}
    for start in range(0, len(video_ids), 50):
        data = youtube_get(
            "videos",
            {"part": "contentDetails,snippet", "id": ",".join(video_ids[start:start + 50])},
            api_key,
        )
        for video in data.get("items", []):
            durations[video["id"]] = iso_duration_seconds(video.get("contentDetails", {}).get("duration"))

    videos = []
    for item in items:
        video_id = item.get("contentDetails", {}).get("videoId")
        if not video_id or video_id not in durations:
            continue
        snippet = item.get("snippet", {})
        videos.append({
            "title": snippet.get("title") or "Untitled video",
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "duration_seconds": durations[video_id],
            "duration": format_duration(durations[video_id]),
        })
    total = sum(video["duration_seconds"] for video in videos)
    return {
        "title": playlist.get("snippet", {}).get("title", "YouTube playlist"),
        "url": f"https://www.youtube.com/playlist?list={playlist_id}",
        "videos": videos,
        "video_count": len(videos),
        "total_seconds": total,
        "total_duration": format_duration(total),
    }


def make_pdf(playlist):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=letter, rightMargin=0.65 * inch, leftMargin=0.65 * inch,
        topMargin=0.65 * inch, bottomMargin=0.65 * inch,
        title=f"{playlist['title']} — Playlist runtime",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="SmallMuted", parent=styles["Normal"], textColor=colors.HexColor("#667085"), fontSize=8, leading=11))
    styles.add(ParagraphStyle(name="VideoTitle", parent=styles["Normal"], fontSize=9, leading=12, textColor=colors.HexColor("#182230")))
    styles.add(ParagraphStyle(name="DurationCell", parent=styles["Normal"], fontSize=9, alignment=TA_RIGHT, textColor=colors.HexColor("#182230")))
    safe_title = playlist["title"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    story = [Paragraph("PLAYLIST RUNTIME", ParagraphStyle("Eyebrow", parent=styles["SmallMuted"], textColor=colors.HexColor("#D14B35"), fontName="Helvetica-Bold", fontSize=9, leading=12)), Spacer(1, 9), Paragraph(safe_title, styles["Title"]), Spacer(1, 5), Paragraph(f"{playlist['video_count']} videos&nbsp;&nbsp; · &nbsp;&nbsp;Total runtime {playlist['total_duration']}", styles["Normal"]), Spacer(1, 5), Paragraph(f'<link href="{playlist["url"]}" color="#D14B35">Open playlist on YouTube</link>', styles["SmallMuted"]), Spacer(1, 20)]
    rows = [[Paragraph("#", styles["SmallMuted"]), Paragraph("VIDEO", styles["SmallMuted"]), Paragraph("DURATION", ParagraphStyle("DurHead", parent=styles["SmallMuted"], alignment=TA_RIGHT))]]
    for index, video in enumerate(playlist["videos"], start=1):
        title = video["title"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        rows.append([Paragraph(str(index), styles["SmallMuted"]), Paragraph(f'<link href="{video["url"]}" color="#182230">{title}</link><br/><font size="7" color="#667085">{video["url"]}</font>', styles["VideoTitle"]), Paragraph(video["duration"], styles["DurationCell"])])
    table = Table(rows, colWidths=[0.38 * inch, 5.82 * inch, 0.95 * inch], repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F2F4F7")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#667085")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#E4E7EC")),
        ("LINEBELOW", (0, 1), (-1, -1), 0.35, colors.HexColor("#EAECF0")),
    ]))
    story.append(table)
    story.extend([Spacer(1, 18), Paragraph(f"TOTAL PLAYLIST RUNTIME <b>{playlist['total_duration']}</b>", ParagraphStyle("Total", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=11, textColor=colors.HexColor("#182230")))])
    doc.build(story)
    return buffer.getvalue()


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/api/generate")
def generate():
    api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not api_key:
        return jsonify(error="Add your YouTube Data API key to the YOUTUBE_API_KEY value in .env, then restart the app."), 503
    try:
        playlist_id = parse_playlist_id((request.get_json(silent=True) or {}).get("url"))
        playlist = get_playlist(playlist_id, api_key)
        if not playlist["videos"]:
            return jsonify(error="No playable videos were found. The playlist may be empty or its videos unavailable."), 422
        pdf = make_pdf(playlist)
        playlist["pdf_base64"] = base64.b64encode(pdf).decode("ascii")
        playlist["filename"] = re.sub(r"[^A-Za-z0-9_-]+", "-", playlist["title"]).strip("-")[:70] or "youtube-playlist"
        return jsonify(playlist)
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except (RuntimeError, requests.RequestException) as error:
        return jsonify(error=str(error) if isinstance(error, RuntimeError) else "Could not reach YouTube. Check your connection and try again."), 502


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5050")), debug=False)
