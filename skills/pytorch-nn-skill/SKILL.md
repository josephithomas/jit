---
name: pytorch-nn-skill
description: "PyTorch neural nets: backprop, optimizers, training loops, .pt / TorchScript export, transfer learning, and basic distributed patterns. Use for: pytorch, neural network, training loop, transfer learning, torchscript."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; CUDA / CPU PyTorch environments
metadata:
  grok:
    tags: [pytorch, nn, deep-learning, transfer-learning]
    related_skills: [scikit-learn-ml-skill, docker-aws-deployment-skill]
---

# PyTorch Neural Network Skill

## When to Use
- Custom models, fine-tuning, transfer learning, research prototypes that need to become production artifacts

## Core Patterns
1. Dataset + DataLoader with proper num_workers and pin_memory
2. Model in `nn.Module`, move to device once
3. Training loop: zero_grad → forward → loss → backward → step
4. Validation every N steps; early stopping
5. Save `state_dict` or TorchScript for deployment

## Transfer Learning
- Freeze backbone, train head, then unfreeze with lower LR
- Common: torchvision models, Hugging Face transformers (via this skill + llms-api)

## Export
```python
torch.save(model.state_dict(), "model.pt")
# or
scripted = torch.jit.script(model)
scripted.save("model.pt")
```

## Gotchas
- Always `.to(device)` both model and tensors
- Detach when accumulating metrics
- Mixed precision (torch.cuda.amp) for speed on GPU
