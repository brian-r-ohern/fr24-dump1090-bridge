# syntax=docker/dockerfile:1
# BuildKit selects a runtime from the target platform, independently of host CPU.
FROM ghcr.io/home-assistant/base:3.24 AS runtime-amd64
LABEL io.hass.arch="amd64"
RUN apk add --no-cache python3 py3-pip py3-numpy ca-certificates
RUN pip3 install --no-cache-dir --break-system-packages solace-pubsubplus==1.11.0

COPY run.sh /run.sh
RUN sed -i 's/\r$//' /run.sh

FROM python:3.14-slim-bookworm AS runtime-arm64
LABEL io.hass.arch="aarch64"
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl tini \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir --only-binary=:all: numpy==2.4.6 solace-pubsubplus==1.11.0
RUN printf '%s\n' '#!/bin/sh' 'exec /usr/local/bin/python3 -u /opt/bridge_bootstrap.py' > /run.sh
ENTRYPOINT ["/usr/bin/tini","--"]

FROM runtime-${TARGETARCH} AS bridge
COPY option_layout.py bridge_config.py bridge_settings.py bridge_bootstrap.py settings_defaults.json /opt/
COPY fr24_dump1090.py /opt/fr24_dump1090.py
COPY swim_tfms.py swim_sfdps.py /opt/
COPY traffic_density.py /opt/traffic_density.py
COPY density_rollups.py density_tiles.py /opt/
COPY density_archive.py /opt/density_archive.py
COPY density_envelopes.py density_envelope_batches.py /opt/
COPY feed_consumers.py /opt/feed_consumers.py
COPY home_pass.py local_history.py history_recording.py motion_state.py motion_patterns.py track_history.py proximity.py sbs_transport.py history_geojson.py /opt/
COPY airport_lookup.py airport_context.py airports.json /opt/
COPY third_party/airports /opt/third_party/airports
COPY dashboard_install.py /opt/dashboard_install.py
COPY dashboard_integration /opt/dashboard_integration
RUN chmod a+x /run.sh

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD curl --fail --silent http://127.0.0.1:8085/health >/dev/null || exit 1

ARG BUILD_VERSION=0.7.4-dev.1
LABEL \
  io.hass.version="${BUILD_VERSION}" \
  io.hass.type="app" \
  org.opencontainers.image.title="Home Assistant App: FR24 dump1090 Bridge" \
  org.opencontainers.image.description="Selected aircraft source to dump1090/readsb aircraft.json bridge"

CMD ["/run.sh"]
