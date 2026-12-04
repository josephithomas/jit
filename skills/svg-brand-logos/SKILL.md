---
name: svg-brand-logos
description: "Search, resolve, and embed over 15,300+ free high-quality SVG logos for developer tools, popular web apps, tech brands, and frameworks. Use for README badges, tech stack sections, dashboard cards, navigation bars, and marketing portfolios."
license: MIT
metadata:
  category: "Diagram and Visual Skills"
  author: "wondermayank"
  upstream: "https://github.com/wondermayank/logos"
  live_explorer: "https://project.wondermayank.in/code/svg/"
  compliance: "SSW Clean Architecture, Karpathy Simplicity, St. Thomas Enterprise Data Security"
  tags: svg, logos, icons, brand, badges, readme, frontend, ui
---

# SVG Brand Logos (15,300+ Developer & Tech Logos)

Provides fast resolution, searching, and embedding patterns for more than **15,300 clean, optimized SVG logos** covering developer tools, programming languages, databases, cloud platforms, and tech brands.

## When to Use
- Adding crisp brand/tech logos to GitHub `README.md` files or documentation.
- Building frontend "Tech Stack", "Integrations", "Partners", or "Built With" sections in web applications.
- Sourcing crisp vector assets for dashboards, presentations, and UI design mockups without raster fuzziness.
- Generating inline SVG React/Vue/Svelte components or standalone `<img src="...">` tags.

---

## Direct Embedding Patterns

### 1. GitHub README & Markdown Badges
Use GitHub raw CDN or project direct links:
```markdown
<!-- Raw SVG direct link -->
<img src="https://raw.githubusercontent.com/wondermayank/logos/main/logos/<slug>.svg" width="36" height="36" alt="Brand Logo" />

<!-- Shields.io with custom brand logo badge -->
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev)
```

### 2. Modern HTML / Responsive Grid
```html
<div class="tech-stack-grid" style="display: flex; gap: 16px; align-items: center; flex-wrap: wrap;">
  <a href="https://github.com" target="_blank" rel="noopener noreferrer">
    <img src="https://raw.githubusercontent.com/wondermayank/logos/main/logos/github.svg" alt="GitHub" width="40" height="40" />
  </a>
  <a href="https://python.org" target="_blank" rel="noopener noreferrer">
    <img src="https://raw.githubusercontent.com/wondermayank/logos/main/logos/python.svg" alt="Python" width="40" height="40" />
  </a>
  <a href="https://cloudflare.com" target="_blank" rel="noopener noreferrer">
    <img src="https://raw.githubusercontent.com/wondermayank/logos/main/logos/cloudflare.svg" alt="Cloudflare" width="40" height="40" />
  </a>
</div>
```

### 3. Inline React SVG Component Wrapper
```tsx
import React from 'react';

interface BrandLogoProps {
  name: string;
  size?: number;
  className?: string;
}

export const BrandLogo: React.FC<BrandLogoProps> = ({ name, size = 32, className = '' }) => {
  const logoUrl = `https://raw.githubusercontent.com/wondermayank/logos/main/logos/${name.toLowerCase()}.svg`;
  return (
    <img
      src={logoUrl}
      alt={`${name} logo`}
      width={size}
      height={size}
      className={`inline-block object-contain ${className}`}
      loading="lazy"
    />
  );
};
```

---

## Operating Directives & Guidelines

1. **Clean Architecture & Maintainability ("Bus Test")**:
   - Keep asset references centralized (e.g., in a constant map or asset registry) rather than hardcoding random URLs in isolated components.
   - Always supply meaningful `alt` text for web accessibility (WCAG compliance).

2. **Performance & Offline Fallbacks**:
   - For mission-critical production apps, download the SVGs locally into your project's `assets/logos/` directory to avoid third-party CDN downtime.
   - SVGs should be clean and optimized without embedded base64 raster blobs.

3. **Trademark Compliance**:
   - All brand logos remain the property of their respective trademark owners. Use in accordance with brand usage guidelines.
