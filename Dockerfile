# One image for both the chat page and the MCP server (docker-compose.yml picks the command).

# The embedding model is fetched once, at build time: resumed if it stalls, checked
# against the hash Chroma expects, then cached by Docker.
FROM curlimages/curl:8.17.0 AS model
RUN cd /tmp \
 && curl --fail --location --retry 10 --retry-all-errors --retry-delay 3 \
         --continue-at - --speed-limit 10000 --speed-time 30 --output onnx.tar.gz \
         https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz \
 && echo "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3  onnx.tar.gz" | sha256sum -c - \
 && tar -xzf onnx.tar.gz


FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 app
WORKDIR /app

# Packages first, so changing the code does not reinstall them.
COPY requirements.txt .
RUN pip install --no-cache-dir --retries 10 --timeout 60 -r requirements.txt

# Where Chroma looks for its model.
COPY --from=model --chown=app:app /tmp/onnx /home/app/.cache/chroma/onnx_models/all-MiniLM-L6-v2/onnx

COPY .streamlit .streamlit
COPY app app
COPY mcp_server mcp_server
COPY data/policies data/policies
COPY streamlit_app.py .

# The policy index is built into the image, so it exists on the first run.
RUN mkdir .chroma && chown app:app .chroma
USER app
RUN python -m app.rag.ingest

CMD ["streamlit", "run", "streamlit_app.py", "--server.address=0.0.0.0", "--server.headless=true"]
