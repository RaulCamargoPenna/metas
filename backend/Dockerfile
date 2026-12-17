FROM python:3.14

WORKDIR /backend

COPY . .

RUN pip install uv

RUN uv sync

# RUN uv run python manage.py collectstatic --noinput

EXPOSE 8000

# CMD ["sh", "-c", "uv run python manage.py migrate && exec uv run gunicorn core.wsgi:application --bind 0.0.0.0:8000 --workers 4"]
CMD ["sh", "-c", "uv run python manage.py migrate && exec uv run python manage.py runserver 0.0.0.0:8000"]