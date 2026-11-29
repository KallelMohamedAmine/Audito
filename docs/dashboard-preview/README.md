# Audit Blanc dashboard previews

Open these standalone previews in a browser to review the dashboard design. They use data from a local Audit Blanc HTML export and work offline. Use the Souk Express demo to compare designs. Keep generated audit files on your machine.

```sh
preaudit run targets/souk-express --no-llm --offline --i-own-this --no-open
```

Use the path printed by the run in place of `path/to/dashboard.html`. Build either layout with the same audit data.

```sh
python docs/dashboard-preview/reference/build.py path/to/dashboard.html audit-blanc-blend.html --variant blend
python docs/dashboard-preview/reference/build.py path/to/dashboard.html audit-blanc-focus.html --variant focus
```

The service map opens by default. When a finding has a recorded route to its component, the preview starts on the highest-risk component with such a route. Choose a step in the highlighted path to inspect that component's findings while retaining the route. Choose **Clear** to return to the full map and priority findings.

**Blend** uses a compact summary strip and an evidence pane alongside the map. Its muted blue palette carries across both panels. The layout draws on the image-to-code study and the typography and spacing guidance in the Awesome Design collection. [Image-to-Code skill](https://github.com/Leonxlnx/imagegen-skills/tree/main/skills/image-to-code) · [Awesome Design reference](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/stripe/DESIGN.md)

**Focus** puts evidence directly below a wide map. It uses a single translucent navigation layer, immediate press feedback, and a bottom evidence sheet that respects reduced-motion preferences. [Apple Design skill](https://github.com/emilkowalski/skills/tree/main/skills/apple-design)

Checkpoint A and the source of every earlier concept are preserved in commit `8cc53a5` on `azouz/dashboard-ui`.

Build the earlier topology, exposure-path, and remediation concepts with `map`, `trace`, and `queue`, respectively.

```sh
python docs/dashboard-preview/concepts/build.py path/to/dashboard.html audit-blanc-concept.html --concept map
```
