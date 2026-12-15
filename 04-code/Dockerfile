# Container image for the Pike Quote Builder prototype.
# Build:  docker build -t pike-quote .
# Run:    docker run --rm -p 8001:8001 pike-quote   then open http://localhost:8001
# On a host such as Render, the PORT setting is used instead of 8001.
FROM python:3.12-slim

# No .pyc files, and logs appear straight away
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install the libraries first, so this step is cached when only the code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the app: engine, web layer and the JSON data files
COPY engine ./engine
COPY web ./web
COPY data ./data

# Make the app readable by every user, whatever the file permissions were on the
# computer that built the image (a Mac often has owner-only files), then add a normal user.
RUN chmod -R a+rX /app && useradd --create-home appuser

# Do not run as the root user
USER appuser

EXPOSE 8001
# No --reload in a container. The app holds no state, so many copies can run side by side.
CMD ["sh", "-c", "exec uvicorn web.main:app --host 0.0.0.0 --port ${PORT:-8001}"]
