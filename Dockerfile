# Base image with Python 3.10
FROM python:3.10-slim

# Install system dependencies for OpenCV (libgl1)
RUN apt-get update && apt-get install -y \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements first (caching layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Create temp dir
RUN mkdir -p temp

# Run the bot
CMD ["python", "main.py"]
