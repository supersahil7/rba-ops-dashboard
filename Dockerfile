FROM python:3.12-slim
WORKDIR /code
# print() and uvicorn request lines go to stdout; without this they sit in a buffer
# and never reach the Render logs if the app stops.
ENV PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
WORKDIR /code
EXPOSE 8000
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
