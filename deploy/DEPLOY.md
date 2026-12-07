# Safe VPS Deployment Guide (`newsbackend`)

Follow these steps on your VPS.
This setup uses an isolated folder, a dedicated Unix socket, and a new Nginx config.
It does not touch any existing project or port on the server.

## 1. Upload Project Code
Copy `newsbackend` to `/home/whmroor/newsbackend` (using `git clone` or `rsync`).

## 2. Create Virtual Environment
```bash
cd /home/whmroor/newsbackend
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

## 3. Configure Environment Variables
```bash
cp .env.example .env
nano .env
```
Set `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, and your PostgreSQL credentials.

## 4. Run Migrations and Collect Static Files
```bash
.venv/bin/python manage.py migrate
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py createsuperuser
mkdir -p /home/whmroor/newsbackend/media
```

## 5. Enable Gunicorn Systemd Service
```bash
sudo cp deploy/newsbackend.service /etc/systemd/system/newsbackend.service
sudo systemctl daemon-reload
sudo systemctl enable --now newsbackend.service
sudo systemctl status newsbackend.service
```

## 6. Enable Isolated Nginx Site
Edit `server_name` in `deploy/nginx-newsbackend.conf` to your client domain.
```bash
sudo cp deploy/nginx-newsbackend.conf /etc/nginx/sites-available/newsbackend
sudo ln -s /etc/nginx/sites-available/newsbackend /etc/nginx/sites-enabled/newsbackend
sudo nginx -t
sudo systemctl reload nginx
```

## 7. Enable HTTPS (Recommended)
```bash
sudo certbot --nginx -d api.your-client-domain.com
```
