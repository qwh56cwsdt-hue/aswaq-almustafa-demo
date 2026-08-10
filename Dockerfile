FROM python:3.12-slim

WORKDIR /app

COPY requirements-demo.txt .
RUN pip install --no-cache-dir -r requirements-demo.txt

COPY app ./app
COPY wsgi.py .

ENV DEMO_MODE=1
ENV PORT=7860
ENV SECRET_KEY=aswaq-demo-online-secret

EXPOSE 7860

CMD ["python", "wsgi.py"]
