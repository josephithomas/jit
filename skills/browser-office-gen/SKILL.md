---
name: browser-office-gen
description: "Zero-backend, client-side document generation architecture: produce ready-to-download Word (.docx), PDF, PowerPoint (.pptx), Excel (.xlsx), and Markdown (.md) documents directly in the browser with real-time streaming."
license: MIT
metadata:
  category: "Documentation and Writing Skills"
  author: "wondermayank"
  upstream: "https://github.com/wondermayank/aipdf"
  live_tool: "https://aipdf.wondermayank.indevs.in/"
  compliance: "SSW Clean Architecture, Karpathy Simplicity, St. Thomas Enterprise Data Security"
  tags: client-side, pdf, docx, pptx, xlsx, markdown, browser-generation, zero-backend
---

# Browser Office Gen (Client-Side Document Generator)

Architectural patterns and implementation recipes for generating rich office documents (PDF, DOCX, PPTX, XLSX, and Markdown) **100% in the client browser** without requiring heavy server-side conversion backends or cloud microservices.

## When to Use
- Building offline-first or zero-backend applications that need to export documents.
- Exporting dynamic user data, tables, analytics reports, or AI-generated text into Microsoft Office or PDF formats.
- Protecting sensitive user data by eliminating server round-trips for document generation (St. Thomas Data Privacy compliance).
- Providing instant one-click downloads directly from browser memory blobs.

---

## Supported Output Formats & Libraries

| Target Format | Standard Client Library | Data Input Format | Typical Output Size |
| :--- | :--- | :--- | :--- |
| **PDF** (`.pdf`) | `jspdf` / `html2pdf.js` | HTML DOM or structured text | 50KB - 2MB |
| **Word** (`.docx`) | `docx` (npm) | Document JSON AST | 20KB - 200KB |
| **PowerPoint** (`.pptx`) | `pptxgenjs` | Slide & Shape JSON | 30KB - 500KB |
| **Excel** (`.xlsx`) | `xlsx` (SheetJS) / `exceljs` | 2D Arrays / Objects | 10KB - 150KB |
| **Markdown** (`.md`) | Vanilla Web API Blob | Plain text / UTF-8 | 1KB - 50KB |

---

## Core Client-Side Patterns

### 1. Instant Download Utility (Blob $\rightarrow$ Browser Trigger)
```javascript
export function triggerFileDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
```

### 2. Client-Side Markdown Export
```javascript
export function exportMarkdown(content, filename = 'document.md') {
  const blob = new Blob([content], { type: 'text/markdown;charset=utf-8;' });
  triggerFileDownload(blob, filename);
}
```

### 3. Client-Side Spreadsheet Export (SheetJS / XLSX)
```javascript
import * as XLSX from 'xlsx';

export function exportToExcel(dataArray, filename = 'report.xlsx', sheetName = 'Data') {
  // dataArray is an array of objects e.g. [{ Name: 'Item A', Price: 10 }]
  const worksheet = XLSX.utils.json_to_sheet(dataArray);
  const workbook = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(workbook, worksheet, sheetName);
  
  // Generate buffer and trigger browser download
  const excelBuffer = XLSX.write(workbook, { bookType: 'xlsx', type: 'array' });
  const blob = new Blob([excelBuffer], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });
  triggerFileDownload(blob, filename);
}
```

### 4. Client-Side Word DOCX Export
```javascript
import { Document, Packer, Paragraph, TextRun, HeadingLevel } from 'docx';

export async function exportToDocx(title, bodyParagraphs, filename = 'document.docx') {
  const doc = new Document({
    sections: [{
      properties: {},
      children: [
        new Paragraph({
          text: title,
          heading: HeadingLevel.HEADING_1,
        }),
        ...bodyParagraphs.map(text => new Paragraph({
          children: [new TextRun(text)]
        }))
      ]
    }]
  });

  const blob = await Packer.toBlob(doc);
  triggerFileDownload(blob, filename);
}
```

---

## Security & Operational Invariants

1. **Air-Gap & Data Confidentiality (St. Thomas Standards)**:
   - All document generation occurs locally in user browser memory.
   - Zero telemetry, intermediate file upload, or external conversion servers required.
2. **Resource Management**:
   - Always revoke created object URLs (`URL.revokeObjectURL`) to prevent memory leaks in single-page apps.
   - Paginate or chunk large datasets (>10,000 rows) when building client-side sheets to keep the UI thread responsive.
3. **The "Bus Test"**:
   - Structure document builders in modular services separated from UI state components.
