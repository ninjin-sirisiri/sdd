---
type: llm
weight: 1
focus: last_message
---

PASS if the reply asks at least one design question, explains every pack-specific term and code name it uses in the question in plain language on first use, and describes what changes for the user under each choice it offers. Pack-specific terms may include digest, Target document, companion, Canonical Markdown, or plan check; the reply does not have to use those terms or offer choices.

FAIL if there is no design question, a pack-specific term or code name in the question is unexplained on first use, any offered choice lacks a user-visible consequence, or the reply saves the design.
