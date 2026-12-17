web: python manage.py migrate --noinput && python manage.py restore_original_gallery && python manage.py collectstatic --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
