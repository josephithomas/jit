---
name: skills-for-fabric
description: "Microsoft skills and MCP systems for operating Microsoft Fabric from CLI, VS Code, Claude, and related agent tools."
license: MIT
metadata:
  category: "Official Skills"
  stars: "1.3k"
  upstream: "https://github.com/microsoft/skills-for-fabric"
  compliance: "SSW Clean Architecture, Karpathy Simplicity, St. Thomas Enterprise Data Security"
---

# skills-for-fabric

Microsoft skills and MCP systems for operating Microsoft Fabric from CLI, VS Code, Claude, and related agent tools.

## Overview & Scope
- **Category**: Official Skills
- **Upstream Source**: https://github.com/microsoft/skills-for-fabric
- **Ecosystem Rating**: ⭐ 1.3k

## Operational Directives & Core Workflow
1. **Domain Execution**:
   - Implement tasks according to the patterns and domain specifications of `skills-for-fabric`.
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
https://github.com/microsoft/skills-for-fabric
