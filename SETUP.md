# Setup & Customization Guide

This repository follows the animated terminal GitHub profile README architecture:
no JavaScript, no third-party stats servers, and no Personal Access Token required.

## 1. Swap in your portrait photo

Place your photo at `source-photo.png` (or pass any image path) and run:

```powershell
pip install -r scripts/requirements-portrait.txt   # optional: installs rembg for bg removal
python scripts/prep_photo.py source-photo.png
python scripts/make_ascii_svg.py
```

Tip: For extra detail on faces, run:

```powershell
$env:COLS=120; python scripts/make_ascii_svg.py
```

(To preview a frozen frame locally without animation, set `$env:STATIC="1"`.)

## 2. Customize your neofetch card

Edit `scripts/profile.json` with your bio, role, stack, projects, and links, then run:

```powershell
python scripts/make_info_card.py
```

## 3. Refresh your contribution heatmap locally

```powershell
pip install -r scripts/requirements.txt
python scripts/fetch_contributions.py
python scripts/render_heatmap_svg.py
```

## 4. Publish to GitHub

1. Create a **public** repository named exactly `Vk18dh` on GitHub: https://github.com/new
2. Push this folder to `main`:

```powershell
git init -b main
git add .
git commit -m "feat: animated terminal profile README"
git remote add origin https://github.com/Vk18dh/Vk18dh.git
git push -u origin main
```

3. Open the **Actions** tab → **Update profile art** → **Run workflow** once to confirm
   daily auto-refresh commits cleanly.
