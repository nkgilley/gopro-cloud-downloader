# Use a lightweight Python base image
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DOWNLOAD_DIR=/app/downloads
ENV DATABASE_URL=sqlite:////app/instance/gopro_media.db

# Set working directory
WORKDIR /app

# Install system dependencies (sqlite3 for manual schema updates if needed)
RUN apt-get update && apt-get install -y sqlite3 && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Create necessary directories
RUN mkdir -p /app/instance /app/downloads

# Expose the Flask port
EXPOSE 5001

# Command to run the application
# We use --host=0.0.0.0 to make it accessible outside the container
CMD ["python", "app.py"]
