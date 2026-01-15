# Use a small official Python base image
FROM python:3.11-slim

# Set working directory inside the container
WORKDIR /app

# Copy dependency file first (if you have requirements.txt)
# This way Docker can cache dependency installation
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of your application code
COPY app.py .
COPY bot_names.txt .
COPY bot_responses.txt .

# Expose port 5000 (Flask runs on 5000)
EXPOSE 5000

# Run the Python program
CMD ["python", "app.py"]
