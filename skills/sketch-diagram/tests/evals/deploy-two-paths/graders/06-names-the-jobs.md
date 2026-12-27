---
type: regex
target: { source: file, path: docs/deploy.sketch.js }
match: contains
pattern: '^(?=[\s\S]*build)(?=[\s\S]*staging)(?=[\s\S]*production)(?=[\s\S]*slack)(?=[\s\S]*smoke)'
flags: 'i'
weight: 1
---

The layout script names what deploy.yml runs: the build, staging, production, the smoke test both deploys run, and the Slack notice.
