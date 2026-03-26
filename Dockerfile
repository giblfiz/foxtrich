# Foxtrich — containerized AI entity framework
# https://github.com/giblfiz/foxtrich

FROM python:3.12-slim

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash \
    curl \
    wget \
    git \
    cron \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js 20 LTS (for Claude CLI and other model CLIs)
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

# Install Claude CLI (baked in so users don't wait on every container start)
RUN npm install -g @anthropic-ai/claude-code

# Python dependencies
RUN pip install --no-cache-dir PyYAML

# Copy framework files
COPY . /opt/foxtrich/

# Bake version into image label for cache-busting
ARG FOXTRICH_VERSION
LABEL foxtrich.version=${FOXTRICH_VERSION}

# Make all scripts executable (including foxtrich launcher which has no .sh extension)
RUN find /opt/foxtrich/scripts -type f -exec chmod +x {} + \
    && find /opt/foxtrich/tools -type f -name '*.py' -exec chmod +x {} + \
    && find /opt/foxtrich/library -type f -name '*.py' -exec chmod +x {} + \
    && find /opt/foxtrich/skills -type f -name '*.py' -exec chmod +x {} +

# Entity home directory — mount a volume here for persistence
RUN mkdir -p /home/entity
VOLUME /home/entity

# Environment
ENV FOXTRICH_HOME=/home/entity
ENV FOXTRICH_FRAMEWORK=/opt/foxtrich
ENV PATH="/opt/foxtrich/scripts:/opt/foxtrich/tools/heartbeat:${PATH}"

# Symlink key commands into home directory so they're always findable
RUN ln -s /opt/foxtrich/scripts/foxtrich /home/entity/foxtrich \
    && ln -s /opt/foxtrich/scripts/init.sh /home/entity/init.sh

WORKDIR /home/entity

CMD ["/bin/bash"]
