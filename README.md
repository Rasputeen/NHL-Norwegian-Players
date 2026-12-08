# Daily NHL player report (free)

Runs every morning on GitHub Actions, publishes a web page on GitHub Pages, and optionally emails it.

## Setup (about 5 minutes)
1. Create a GitHub repo (public is simplest; Pages on private repos needs a paid plan) and upload these files.
2. **Settings → Pages**: Source = "Deploy from a branch", Branch = `main`, folder = `/docs`.
3. **Actions tab → Daily NHL report → Run workflow** to generate the first report.
4. Your page: `https://<your-username>.github.io/<repo-name>/`

## Add / remove players
Edit `players.txt` on github.com (pencil icon), one name per line, commit. The page refreshes automatically.

## Optional: email
Settings → Secrets and variables → Actions → New repository secret:
- `SMTP_USER` (e.g. your Gmail address), `SMTP_PASS` (Gmail **App Password**), `MAIL_TO` (comma-separated recipients)
- `SMTP_HOST` only if not Gmail (default smtp.gmail.com, port 587)

## Test locally
`python report.py --demo` (fake data) or `python report.py --date 2026-12-07`
