FROM python:3.13-slim
WORKDIR /app
RUN useradd --system --uid 10001 --create-home clouddesk
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY clouddesk_assistant ./clouddesk_assistant
USER 10001
ENV PORT=8080
EXPOSE 8080
CMD ["python", "-m", "clouddesk_assistant"]
