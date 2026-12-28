# Pappu Singhara Shop — Production Deployment Guide

## 1. Pre-Deployment Checklist
1. **Change the Default Admin Password**:
   Log in locally at `/admin/login` (`admin` / `pappu123`) and update the password via **Change Password** (`/admin/change-password`). In production (`FLASK_ENV=production`), the default password `pappu123` is blocked.
2. **Generate a Strong `SECRET_KEY`**:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
3. **Environment Variables** (see `.env.example`):
   - `FLASK_ENV=production`
   - `FLASK_DEBUG=false`
   - `SECRET_KEY=<your-generated-64-char-hex-key>`
   - `DATABASE_PATH=<persistent-disk-path>/foodiehub.db`
   - `UPLOAD_FOLDER=<persistent-disk-path>/uploads/foods`

---

## 2. Deploying on Render
1. Push your repository to GitHub (`.gitignore` excludes `instance/`, `.env`, and `static/uploads/`).
2. Create a **New Web Service** on [Render](https://render.com) connected to your repo.
3. Configure:
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60` (also defined in `Procfile`)
4. **Add a Persistent Disk** (required so SQLite & uploaded food images survive redeployments):
   - Mount Path: `/var/data`
5. **Add Environment Variables**:
   - `FLASK_ENV=production`
   - `FLASK_DEBUG=false`
   - `SECRET_KEY=<your-random-secret>`
   - `DATABASE_PATH=/var/data/foodiehub.db`
   - `UPLOAD_FOLDER=/var/data/uploads/foods`
6. Deploy! Render automatically provides HTTPS.

---

## 3. Deploying on PythonAnywhere
1. Open a Bash console on PythonAnywhere and clone your repository:
   ```bash
   git clone <your-repo-url> ~/pappu-singhara-shop
   cd ~/pappu-singhara-shop
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
2. Go to the **Web** tab → **Add a new web app** → **Manual configuration** → **Python 3.x**.
3. Set **Virtualenv** to `/home/<username>/pappu-singhara-shop/venv`.
4. Edit the **WSGI configuration file** to load `wsgi.py` and set environment variables:
   ```python
   import os
   import sys

   path = '/home/<username>/pappu-singhara-shop'
   if path not in sys.path:
       sys.path.insert(0, path)

   os.environ['FLASK_ENV'] = 'production'
   os.environ['FLASK_DEBUG'] = 'false'
   os.environ['SECRET_KEY'] = '<your-random-secret>'
   os.environ['DATABASE_PATH'] = '/home/<username>/pappu-singhara-shop/instance/foodiehub.db'

   from wsgi import app as application
   ```
5. Under **Static files**, map `/static/` to `/home/<username>/pappu-singhara-shop/static`.
6. Enable **Force HTTPS** and click **Reload**.

---

## 4. Database & Image Backup Procedures
- **SQLite Backup** (safe while app is running):
  ```bash
  sqlite3 /var/data/foodiehub.db ".backup '/var/data/backups/foodiehub_$(date +%F).db'"
  ```
- **Uploaded Images Backup**:
  Archive `/var/data/uploads/foods` (or `static/uploads/foods`):
  ```bash
  tar -czf foods_images_$(date +%F).tar.gz /var/data/uploads/foods
  ```
