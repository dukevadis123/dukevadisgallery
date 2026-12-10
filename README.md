# DukeVadis Gallery

Django gallery site with SQLite for local development and PostgreSQL plus
Cloudinary or S3 storage for production.

## Local development (Windows PowerShell)

From this directory:

```powershell
py -m venv ..\.venv
& '..\.venv\Scripts\python.exe' -m pip install -r requirements.txt
& '..\.venv\Scripts\python.exe' manage.py migrate
& '..\.venv\Scripts\python.exe' manage.py runserver
```

Local development uses SQLite and stores uploaded media in `media/`.

## Deploying on Railway

1. Connect this GitHub repository to a Railway service and add a PostgreSQL
   database. Railway supplies the `DATABASE_URL` used by the app.
2. Set these variables on the Railway web service:
   - `DJANGO_SECRET_KEY`: a long, unique secret.
   - `DJANGO_ALLOWED_HOSTS`: the Railway hostname, without `https://`.
   - `CSRF_TRUSTED_ORIGINS`: the site origin, including `https://`.
   - `CLOUDINARY_URL`: the Cloudinary API URL for persistent uploaded media.
   - `SITE_URL` and `BASE_URL`: the public site URL, including `https://`.
3. Use `python manage.py migrate && python manage.py collectstatic --noinput`
   as the Railway pre-deploy command.
4. The `Procfile` starts Gunicorn. WhiteNoise serves collected static assets.

Never commit `.env` files, production credentials, local databases, or uploaded
media. Use `.env.example` as a reference for local configuration.
