---
name: docker-aws-deployment-skill
description: "Docker containers and AWS deployment for AI services: Dockerfiles, multi-stage builds, ECS, EKS, SageMaker, Bedrock, IAM least privilege. Use for: docker, ecs, eks, sagemaker, bedrock, deploy."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; any cloud-deployable project
metadata:
  grok:
    tags: [docker, aws, ecs, eks, sagemaker, bedrock]
    related_skills: [python-automation-skill, git-github-skill]
---

# Docker & AWS Deployment Skill

## When to Use
- Packaging AI services for production and deploying to AWS

## Docker Rules
1. Multi-stage builds
2. Non-root user
3. Minimal base images (python:slim, distroless where possible)
4. No secrets in image layers
5. Healthcheck + proper signal handling

## AWS Targets
- **ECS / Fargate**: simplest for most web/API services
- **EKS**: when Kubernetes is already required
- **SageMaker**: managed training / inference endpoints
- **Bedrock**: managed foundation models + agents

## IAM
- Least privilege always
- Prefer task roles / instance profiles over long-lived keys
- Audit with vibe-security-skill before production

## Gotchas
- Large model weights → use volume mounts or model registry, not baked into image when possible
- Cold starts on serverless — keep warm or accept latency
- Always set resource limits (CPU / memory)
