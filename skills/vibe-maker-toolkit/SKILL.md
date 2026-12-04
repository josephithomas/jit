---
name: vibe-maker-toolkit
description: "Zero-cost vibe coding toolkit and deployment blueprints: rapid styling systems (Bento grids, Glassmorphism, Claymorphism, Brutalism), free edge subdomains (Cloudflare, Vercel, is-a.dev), secure serverless Telegram webhook notifications, and SEO/AEO/GEO optimization checklist."
license: MIT
metadata:
  category: "Workflow Automation Skills"
  author: "wondermayank"
  upstream: "https://github.com/wondermayank/website_maker"
  live_guide: "https://make.wondermayank.in"
  compliance: "SSW Clean Architecture, Karpathy Simplicity, St. Thomas Enterprise Data Security"
  tags: vibe-coding, frontend, bento-grid, glassmorphism, telegram-bot, cloudflare-pages, seo, aeo, geo
---

# Vibe Maker Toolkit (Zero-Cost Web Prototyping & Edge Deployment)

A comprehensive guide and reference implementation for rapid "vibe coding", allowing developers and non-developers to build, style, and ship professional modern web applications at zero hosting or tooling cost.

## When to Use
- Prototyping landing pages, micro-tools, portfolio showcases, or dashboards with modern UI aesthetics.
- Implementing trending modern CSS patterns: **Bento Grid**, **Glassmorphism**, **Claymorphism**, or **Neo-Brutalism**.
- Setting up free production edge hosting and subdomains (Cloudflare Pages, Vercel, `is-a.dev`).
- Wiring instant notifications via Telegram bot webhooks without paid third-party push services.
- Auditing new projects against **SEO**, **AEO** (Answer Engine Optimization), and **GEO** (Generative Engine Optimization) standards.

---

## 1. Modern CSS Aesthetic Directives

### Bento Grid Layout
```css
.bento-container {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  grid-auto-rows: 220px;
  gap: 16px;
  max-width: 1200px;
  margin: 0 auto;
}
.bento-card-large {
  grid-column: span 2;
  grid-row: span 2;
}
```

### Glassmorphism Card
```css
.glass-card {
  background: rgba(255, 255, 255, 0.08);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 16px;
  box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
}
```

### Neo-Brutalist Button
```css
.brutalist-button {
  background: #ffde59;
  color: #000;
  border: 3px solid #000;
  box-shadow: 4px 4px 0px #000;
  font-weight: 800;
  padding: 12px 24px;
  cursor: pointer;
  transition: transform 0.1s, box-shadow 0.1s;
}
.brutalist-button:active {
  transform: translate(2px, 2px);
  box-shadow: 2px 2px 0px #000;
}
```

---

## 2. Secure Serverless Telegram Webhook Notifications

> [!WARNING] St. Thomas & Security Compliance
> Never hardcode `BOT_TOKEN` in client-side HTML/JS! Anyone can extract it and compromise your bot. Always relay through an edge worker or serverless function with environment variables.

### Cloudflare Worker / Serverless Relay (`worker.js`):
```javascript
export default {
  async fetch(request, env) {
    if (request.method !== 'POST') {
      return new Response('Method Not Allowed', { status: 405 });
    }
    const { name, email, message } = await request.json();
    
    // Validate inputs
    if (!message) return new Response('Bad Request', { status: 400 });

    const text = `*New Lead / Vibe Message*\n*From:* ${name || 'Anonymous'} (${email || 'No email'})\n*Message:* ${message}`;
    const telegramUrl = `https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`;

    const res = await fetch(telegramUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        chat_id: env.TELEGRAM_CHAT_ID,
        text: text,
        parse_mode: 'Markdown'
      })
    });

    return new Response(JSON.stringify({ ok: res.ok }), {
      headers: { 'Content-Type': 'application/json' }
    });
  }
};
```

---

## 3. Deployment & Free Subdomains Strategy

| Host Platform | Best Suited For | Subdomain Options |
| :--- | :--- | :--- |
| **Cloudflare Pages** | Static & JAMstack with global low-latency CDN | `*.pages.dev` + custom domains |
| **Vercel** | React / Next.js / Serverless API routes | `*.vercel.app` |
| **Netlify** | Static sites + built-in contact forms | `*.netlify.app` |
| **is-a.dev** | Open source developer identity domains | `you.is-a.dev` (via GitHub PR) |

---

## 4. Full-Spectrum SEO, AEO & GEO Checklist

1. **SEO Basics**:
   - Unique title tag `<title>Product - Core Value Proposition</title>` and meta description on every page.
   - Strictly single `<h1>` tag with logically nested `<h2>` and `<h3>` tags.
   - Clean XML sitemap (`/sitemap.xml`) and search engine permissions (`/robots.txt`).
2. **AEO (Answer Engine Optimization)**:
   - Provide direct, declarative answers (40-60 words) immediately beneath key questions before diving into long explanations.
   - Embed FAQ Page JSON-LD schema markup for direct rich snippets.
3. **GEO (Generative Engine Optimization)**:
   - Structure data in clean markdown tables and bulleted key points to facilitate clear LLM citations.
   - Maintain clear factual sourcing, entity definitions, and explicit terminology.
