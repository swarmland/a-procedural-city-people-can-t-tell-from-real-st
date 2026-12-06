FROM python:3.15-slim AS corpus
WORKDIR /build
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY render_street.py prepare_corpus.py ./
COPY reference/philadelphia ./reference/philadelphia
RUN python prepare_corpus.py /corpus

FROM python:3.15-slim
WORKDIR /app
COPY requirements-service.txt .
RUN python -m pip install --no-cache-dir -r requirements-service.txt \
    && groupadd --gid 10001 street \
    && useradd --uid 10001 --gid street --no-create-home street \
    && install -d -o street -g street /data
COPY --from=corpus /corpus ./corpus
COPY app.py study_results.py ./
COPY templates ./templates
COPY static ./static
USER street
VOLUME ["/data"]
EXPOSE 8080
ENTRYPOINT ["python", "app.py", "--host", "0.0.0.0", "--corpus", "/app/corpus", "--database", "/data/results.sqlite"]
CMD ["--secure-cookie"]
