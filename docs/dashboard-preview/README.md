# Audit Blanc dashboard previews

Open these standalone previews in a browser to review the dashboard design. They use data from a local Audit Blanc HTML export and work offline. Use the Souk Express demo to compare designs. Keep generated audit files on your machine.

```sh
preaudit run targets/souk-express --no-llm --offline --i-own-this --no-open
```

Use the path printed by the run in place of `path/to/dashboard.html`. Build the reference design with the service map and connection matrix.

```sh
python docs/dashboard-preview/reference/build.py path/to/dashboard.html audit-blanc-preview.html
```

Build the earlier topology, exposure-path, and remediation concepts with `map`, `trace`, and `queue`, respectively.

```sh
python docs/dashboard-preview/concepts/build.py path/to/dashboard.html audit-blanc-concept.html --concept map
```
