---
name: elastic-agent-skills
description: "Official Elastic skills for agents working with Elastic products, search, observability, and related platform tasks."
license: MIT
metadata:
  category: "Platform Skills"
  stars: "605"
  upstream: "https://github.com/elastic/agent-skills"
  compliance: "SSW Clean Architecture, Karpathy Simplicity, St. Thomas Enterprise Data Security"
---

# Elastic Agent Skills

Official Elastic skills for agents working with Elastic products, search, observability, and related platform tasks.

## Overview & Scope
- **Category**: Platform Skills
- **Upstream Source**: https://github.com/elastic/agent-skills
- **Ecosystem Rating**: ⭐ 605

## Operational Directives & Core Workflow
1. **Domain Execution**:
   - Implement tasks according to the patterns and domain specifications of `Elastic Agent Skills`.
   - Enforce Clean Architecture: isolate core domain logic from presentation and external infrastructure.
   - Pass the "Bus Test": generate clear, self-documenting, and maintainable artifacts that any developer can understand and extend.

2. **Security & Data Confidentiality (St. Thomas Standards)**:
   - Never output, log, or commit private keys, secrets, credentials, or protected institutional/enterprise datasets.
   - Execute strictly within sanctioned local boundaries and authorized development sandboxes.

3. **Engineering Rigor & Verification (Karpathy & Superpowers)**:
   - Plan and verify before committing modifications (`planning-with-files`).
   - Make tight, surgical changes; avoid unrequested refactoring or cosmetic churn.
   - Validate outcomes against observable evidence (compiler output, test suites, or execution telemetry).

## Upstream Documentation & Reference
Refer to the upstream repository for supplementary tools, schemas, and templates:
https://github.com/elastic/agent-skills
