# DukeVadis Gallery

Django gallery site with SQLite as the local default, optional PostgreSQL via
`DATABASE_URL`, and Cloudinary or S3 storage for production.

## Local development (Windows PowerShell)

From this directory:

```powershell
py -m venv ..\.venv
& '..\.venv\Scripts\python.exe' -m pip install -r requirements.txt
& '..\.venv\Scripts\python.exe' manage.py migrate
& '..\.venv\Scripts\python.exe' manage.py runserver
```

Local development uses SQLite and stores uploaded media in `media/` by default.
To connect the local site to Railway PostgreSQL, add `DATABASE_URL` to the
ignored `.env` file using Railway's public PostgreSQL connection URL. Do not
commit or share that URL; Railway's private/internal URL is not reachable from
your computer.

## Deploying on Railway

1. Connect this GitHub repository to a Railway service and add a PostgreSQL
   database. Railway supplies the `DATABASE_URL` used by the app.
2. Set these variables on the Railway web service:
   - `DJANGO_SETTINGS_MODULE`: `config.settings.production`.
   - `DJANGO_SECRET_KEY`: a long, unique secret.
   - `DJANGO_ALLOWED_HOSTS`: the Railway hostname, without `https://`. This can
     be omitted when `RAILWAY_PUBLIC_DOMAIN` is available.
   - `CSRF_TRUSTED_ORIGINS`: the site origin, including `https://`.
   - `CLOUDINARY_URL`: the Cloudinary API URL for persistent uploaded media.
   - `SITE_URL` and `BASE_URL`: the public site URL, including `https://`.
3. Use `python manage.py migrate && python manage.py collectstatic --noinput`
   as the Railway pre-deploy command.
4. After importing or adding artworks, run `python manage.py seed_home_banners`
   to create up to 16 starter slides. Manage and upload banners in Django admin.
5. The `Procfile` starts Gunicorn. WhiteNoise serves collected static assets.

Never commit `.env` files, production credentials, local databases, or uploaded
media. Use `.env.example` as a reference for local configuration.

## Cloudinary media storage

Production media storage can use Cloudinary for persistent uploads:

1. Create or open a Cloudinary product environment.
2. Copy the API Environment Variable from the Cloudinary dashboard. It looks
   like `cloudinary://API_KEY:API_SECRET@CLOUD_NAME`.
3. In Railway, set `CLOUDINARY_URL` on the `dukevadisgallery` service to that
   value. Set it as a sealed/secret variable and never commit or share it.
4. Redeploy the service. Existing seed images will be uploaded to Cloudinary
   automatically when the startup seeding command detects a missing image.

Once `CLOUDINARY_URL` is present, Django uses Cloudinary instead of local
filesystem storage for new uploads.
