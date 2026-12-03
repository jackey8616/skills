---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*export_csv_rows)(?=[\s\S]*jobs\.yaml:3(?!\d))(?=[\s\S]*[Nn]ot offered)'
weight: 1
---

The reply lists export_csv_rows as not offered, with the occurrence that blocks it, jobs.yaml:3.
