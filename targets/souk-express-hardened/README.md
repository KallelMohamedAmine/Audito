# Souk Express hardened

This snapshot applies configuration hardening to the fictional Souk Express
store. It demonstrates TLS and segmented networks, pinned images, service
resource limits, bounded logs, backup configuration and non-root execution.
The data-store maintenance binding is loopback-only. The worker remains
isolated on its own internal network.

Audit the configuration files as text. The reserved image registry,
certificate paths and health-check paths are evidence placeholders.
A backup declaration is evidence of an intended control. Restore testing
would require separate operational evidence.
