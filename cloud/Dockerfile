FROM python:3.13-slim
WORKDIR /srv/naanaa
COPY app ./app
COPY packages.py ./packages.py
ENV PORT=8765 HOST=0.0.0.0 NAANAA_DATA=/data PYTHONUNBUFFERED=1
RUN mkdir -p /data && useradd -m naanaa && chown -R naanaa:naanaa /data /srv/naanaa
USER naanaa
EXPOSE 8765
CMD ["python", "app/server.py"]
