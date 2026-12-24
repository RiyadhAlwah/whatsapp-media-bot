FROM node:20-bookworm-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 CHROMIUM_PATH=/usr/bin/chromium DATA_DIR=/data
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-pip chromium ffmpeg ca-certificates fonts-noto-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY package.json ./
RUN npm install --omit=dev
COPY requirements.txt ./
RUN pip3 install --break-system-packages --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /data/sessions /data/database /data/downloads /data/temp /data/logs && chmod +x start-cloud.sh
CMD ["bash","start-cloud.sh"]
