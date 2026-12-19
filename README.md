# Playlist Ledger

A small local web app that turns a YouTube playlist into a clickable PDF containing the video list, each video's duration, and the summed playlist runtime.

## Run locally

1. Install Python 3.10 or later (`python` command available in PowerShell).
2. Create a YouTube Data API v3 key in a Google Cloud project with **YouTube Data API v3** enabled.
3. Copy `.env.example` to `.env` and replace the placeholder with the API key.
4. In this folder, run:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python app.py
   ```

5. Open [http://127.0.0.1:5050](http://127.0.0.1:5050).

On Windows, after setup you can start the server by double-clicking `Start Playlist Ledger.bat`. It opens the site and a minimized server console; keep that console open while using the site. Opening `templates/index.html` directly only displays the page; playlist generation needs the running server.

The key stays in the server-side `.env` file and is never sent to the browser. Public and unlisted playlists are supported; private playlists and unavailable videos cannot be read through a public API key. YouTube API quota and Google Cloud project settings apply.

## Deploying

The app is configured for Vercel's Flask runtime. Import this repository as a Vercel project, then add `YOUTUBE_API_KEY` in the project's Environment Variables and redeploy. The key is intentionally not stored in the repository or frontend code. Vercel serves the files in `public/` from its CDN; the Flask app also serves `public/static/` when running locally.
