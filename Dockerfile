FROM python:3.15-slim@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e AS python-base

FROM python-base AS corpus
WORKDIR /build
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY render_street.py prepare_corpus.py ./
COPY reference/philadelphia ./reference/philadelphia
RUN python prepare_corpus.py /corpus

FROM python-base
WORKDIR /app
COPY requirements-service.txt .
RUN python -m pip install --no-cache-dir -r requirements-service.txt \
    && groupadd --gid 10001 street \
    && useradd --uid 10001 --gid street --no-create-home street \
    && install -d -o street -g street /data
COPY --from=corpus /corpus ./corpus
COPY app.py study_results.py study_enrollment.py ./
COPY templates ./templates
COPY static ./static
USER street
VOLUME ["/data"]
EXPOSE 8080
ENTRYPOINT ["python", "app.py", "--host", "0.0.0.0", "--corpus", "/app/corpus", "--database", "/data/results.sqlite"]
CMD ["--secure-cookie"]
