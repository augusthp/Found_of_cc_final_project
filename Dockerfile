FROM python:3.12-slim

WORKDIR /app

# Dependencies first, so a change to server.py does not invalidate the cached
# pip install layer.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY server.py .

EXPOSE 5000

CMD ["python", "server.py"]
