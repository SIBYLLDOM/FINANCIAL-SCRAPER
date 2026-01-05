FROM python:3.9-slim

# Install system dependencies for Playwright
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps
COPY requirements.txt .
# If requirements.txt doesn't exist, we install manually:
RUN pip install playwright requests beautifulsoup4 redis fastapi uvicorn

# Install Playwright Browsers
RUN playwright install --with-deps chromium

# Copy code
COPY . .

# Command
CMD ["python", "worker.py"]
