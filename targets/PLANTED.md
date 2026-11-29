# Souk Express demo answer key

Use these synthetic files to check Audit Blanc's static findings. The table gives
the expected control and a witness line. For missing settings, the witness is the
service or file where a reviewer would expect the setting.

| Detector | ANCS control | Snapshot evidence | Expected finding |
| --- | --- | --- | --- |
| D-NET-02 | 8.22 | [Compose L4](souk-express/docker-compose.yml#L4), [L19](souk-express/docker-compose.yml#L19), [L24](souk-express/docker-compose.yml#L24) | The published gateway, database and cache share the default network. |
| D-NET-03 | 8.20 or 8.24 | [Nginx L3](souk-express/nginx/nginx.conf#L3) | The declared gateway listens on HTTP without a TLS block or redirect. |
| D-PRIV-01 | 8.2 | [Compose L11](souk-express/docker-compose.yml#L11), [Dockerfile L2](souk-express/api/Dockerfile#L2) | The API snapshot declares no non-root user. |
| D-CFG-01 | 8.9 or 8.31 | [Compose L16](souk-express/docker-compose.yml#L16) | The API snapshot enables debug mode. |
| D-CFG-02 | 8.9 | [Compose L25](souk-express/docker-compose.yml#L25) | The cache image uses the floating `latest` tag. |
| D-CAP-01 | 8.6 | [Compose L4](souk-express/docker-compose.yml#L4), [L11](souk-express/docker-compose.yml#L11), [L19](souk-express/docker-compose.yml#L19), [L24](souk-express/docker-compose.yml#L24), [L27](souk-express/docker-compose.yml#L27) | The gateway, API, database, cache and worker omit CPU and memory limits. |
| D-RED-01 | 8.14 | [Compose L11](souk-express/docker-compose.yml#L11), [L19](souk-express/docker-compose.yml#L19), [L24](souk-express/docker-compose.yml#L24), [L27](souk-express/docker-compose.yml#L27) | The API, database, cache and worker omit restart policies and health checks. |
| D-BAK-01 | 8.13 | [Compose L23](souk-express/docker-compose.yml#L23) | The database has a persistent volume and the snapshot has no backup declaration. |
| D-LOG-01 | 8.15 | [Compose L11](souk-express/docker-compose.yml#L11), [L27](souk-express/docker-compose.yml#L27) | The snapshot omits API and worker logging configuration. |
| D-SEC-01 / D-SEC-02 | 8.12 | [Baseline environment sample](souk-express/.env#L2) | Redact the synthetic sentinel value and report the checked-in environment file. |

The isolated worker is the legitimate publication case. Its
[binding](souk-express/docker-compose.yml#L35) is on loopback and its
[network](souk-express/docker-compose.yml#L38) is internal, so there should be no
direct Internet-to-worker edge. The hardened twin adds a second example using a
[long-form database port binding](souk-express-hardened/docker-compose.yml#L48).
Both configurations require separate operational evidence for TLS, logging,
backup and restore.

The snapshots have placeholder images and no application runtime or dependency
manifests. The baseline environment value is an unconsumed redaction sentinel.
The demo measures static configuration checks. Ownership authorization and
advisory-based findings are outside the demo's coverage.
