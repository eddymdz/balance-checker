FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY check_balance.py .

ENTRYPOINT ["python", "check_balance.py"]
CMD ["--help"]
