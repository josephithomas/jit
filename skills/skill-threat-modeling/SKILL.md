---
name: skill-threat-modeling
description: "Code-first deep risk analysis skill with STRIDE threat modeling and security review workflows."
license: MIT
metadata:
  category: "Security Review Skills"
  stars: "350"
  upstream: "https://github.com/fr33d3m0n/threat-modeling"
  compliance: "SSW Clean Architecture, Karpathy Simplicity, St. Thomas Enterprise Data Security"
---

# skill-threat-modeling

Code-first deep risk analysis skill with STRIDE threat modeling and security review workflows.

## Overview & Scope
- **Category**: Security Review Skills
- **Upstream Source**: https://github.com/fr33d3m0n/threat-modeling
- **Ecosystem Rating**: ⭐ 350

## Operational Directives & Core Workflow
1. **Domain Execution**:
   - Implement tasks according to the patterns and domain specifications of `skill-threat-modeling`.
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
https://github.com/fr33d3m0n/threat-modeling
