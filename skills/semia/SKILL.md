---
name: semia
description: "Security audit tool for agent skills that reads skill files, extracts possible actions, and reports risky capabilities without executing them."
license: MIT
metadata:
  category: "Security Review Skills"
  stars: "614"
  upstream: "https://github.com/berabuddies/Semia"
  compliance: "SSW Clean Architecture, Karpathy Simplicity, St. Thomas Enterprise Data Security"
---

# Semia

Security audit tool for agent skills that reads skill files, extracts possible actions, and reports risky capabilities without executing them.

## Overview & Scope
- **Category**: Security Review Skills
- **Upstream Source**: https://github.com/berabuddies/Semia
- **Ecosystem Rating**: ⭐ 614

## Operational Directives & Core Workflow
1. **Domain Execution**:
   - Implement tasks according to the patterns and domain specifications of `Semia`.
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
https://github.com/berabuddies/Semia
