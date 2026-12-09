FROM node:24-bookworm-slim@sha256:01d566e8d94d8c619591d78652babfccd3c6992a3dffa9ed5ab39e11cf6c70e9 AS node
FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b
ARG REVISION=development
LABEL org.opencontainers.image.source="https://github.com/example-org/agent-wiki"
LABEL org.opencontainers.image.revision=$REVISION
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LEARNING_REVISION=$REVISION
COPY --from=node /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY learning/requirements.lock learning/pyproject.toml ./
COPY learning/agent_learning ./agent_learning
COPY learning/install-agent.py ./install-agent.py
COPY .agents/skills/ ./canonical-skills/
COPY source/bin/wiki.js source/bin/wiki-remote.js /opt/wiki/source/bin/
COPY source/themes/wiki/source/js/search-core.js /opt/wiki/source/themes/wiki/source/js/search-core.js
RUN node --version && pip install --no-cache-dir -r requirements.lock && pip install --no-cache-dir --no-deps . \
    && chmod -R a+rX /app /opt/wiki \
    && groupadd --gid 10001 learning && useradd --uid 10001 --gid 10001 --no-create-home learning
USER 10001:10001
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=6 \
 CMD python -c "import os,urllib.request; from agent_learning.transport import unix_request; assert unix_request('/proxy/api.sock')[0]==200 if os.environ.get('LEARNING_ACCESS_MODE')=='trusted-lan' else urllib.request.urlopen('http://127.0.0.1:8091/healthz',timeout=2).status==200"
CMD ["python", "-m", "agent_learning.serve"]
