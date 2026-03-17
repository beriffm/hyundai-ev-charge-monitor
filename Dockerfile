FROM python:3.12-alpine

LABEL maintainer="https://github.com/beriffm/hyundai-ev-charge-monitor"
LABEL description="Hyundai/Kia EV Charge Monitor – nightly charge level checker with Telegram alerts"

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./
RUN mkdir -p /app/logs

VOLUME /app/logs
ENV TZ=Europe/Berlin

HEALTHCHECK --interval=60s --timeout=10s --retries=3 \
  CMD pgrep -f monitor.py || exit 1

CMD ["python3", "-u", "monitor.py"]
