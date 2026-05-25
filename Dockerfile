FROM onlyoffice/documentserver:8.0

USER root

ENV PYTHONUNBUFFERED=1

RUN apt-get update && \
    apt-get install -y \
        python3 \
        python3-pip && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

RUN pip3 install -r requirements.txt

COPY . /app

RUN mkdir -p \
    /app/files/uploads \
    /app/files/output \
    /app/temp

COPY supervisord.conf \
    /etc/supervisor/conf.d/pdf-converter.conf