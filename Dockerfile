FROM python:3.11-alpine

WORKDIR /app

RUN apk add --no-cache wget curl tar git

ARG TARGETARCH
ENV SHOULTRRR_VERSION="v0.29.0"

RUN case "$TARGETARCH" in \
        amd64) arch=amd64; checksum=e798563226e9730392c88f7c16cc38ce86271f17e48bcf3172648f40e1723ffd ;; \
        arm64) arch=arm64v8; checksum=51d225cdf86a8eb0bd340477ba19179f1f2845d514cabceac4c5bb315c5d96c8 ;; \
        *) echo "Unsupported architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac && \
    version="${SHOULTRRR_VERSION#v}" && \
    wget "https://github.com/nicholas-fedor/shoutrrr/releases/download/${SHOULTRRR_VERSION}/shoutrrr_linux_${arch}_${version}.tar.gz" -O /tmp/shoutrrr.tar.gz && \
    echo "${checksum}  /tmp/shoutrrr.tar.gz" | sha256sum -c - && \
    tar -xzf /tmp/shoutrrr.tar.gz -C /usr/local/bin/ shoutrrr && \
    mkdir -p /usr/local/share/licenses/shoutrrr && \
    tar -xzf /tmp/shoutrrr.tar.gz -C /usr/local/share/licenses/shoutrrr LICENSE.md THIRD_PARTY_NOTICES.md && \
    chmod a+x /usr/local/bin/shoutrrr && \
    rm /tmp/shoutrrr.tar.gz

RUN apk del wget tar

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY shoutrrr-web.py .
COPY shoutrrr_web ./shoutrrr_web

ENV PORT=80

EXPOSE $PORT

HEALTHCHECK CMD curl --fail http://localhost:$PORT/health || exit 1

CMD ["python", "shoutrrr-web.py"]

