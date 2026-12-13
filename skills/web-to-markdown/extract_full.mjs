#!/usr/bin/env node
import puppeteer from 'puppeteer-extra';
import StealthPlugin from 'puppeteer-extra-plugin-stealth';
import AnonymizeUAPlugin from 'puppeteer-extra-plugin-anonymize-ua';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { Readability } from '@mozilla/readability';
import { JSDOM } from 'jsdom';
import TurndownService from 'turndown';

const CHROME_UA =
  'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36';

puppeteer.use(StealthPlugin());
puppeteer.use(
  AnonymizeUAPlugin({
    customFn: () => CHROME_UA,
    stripHeadless: true
  })
);

function resolveChromeExecutablePath() {
  const candidates = [
    process.env.CHROME_PATH,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge'
  ].filter(Boolean);

  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }

  return undefined;
}

function htmlToMarkdown(title, byline, excerpt, htmlContent) {
  const turndown = new TurndownService({
    headingStyle: 'atx',
    codeBlockStyle: 'fenced',
    bulletListMarker: '-',
    emDelimiter: '_'
  });

  turndown.addRule('removeEmptyLinks', {
    filter: 'a',
    replacement(content, node) {
      const href = node.getAttribute('href');
      if (!href) {
        return content;
      }
      const text = content.trim() || href;
      return `[${text}](${href})`;
    }
  });

  const bodyMarkdown = turndown.turndown(htmlContent).trim();
  const lines = [];

  if (title) {
    lines.push(`# ${title.trim()}`);
    lines.push('');
  }

  if (byline) {
    lines.push(`> Author: ${byline.trim()}`);
    lines.push('');
  }

  if (excerpt) {
    lines.push(`> ${excerpt.trim()}`);
    lines.push('');
  }

  lines.push(bodyMarkdown);
  return lines.join('\n').trim();
}

(async () => {
  const url = 'https://waytoagi.feishu.cn/wiki/VKuaw7GETi9J5Mkx3mncDrQCnke';
  const browser = await puppeteer.launch({
    headless: true,
    executablePath: resolveChromeExecutablePath(),
    userDataDir: process.env.CHROME_USER_DATA_DIR || path.join(os.homedir(), 'Library', 'Application Support', 'Google', 'Chrome', 'Default'),
    args: [
      '--no-sandbox',
      '--disable-setuid-sandbox',
      '--disable-dev-shm-usage',
      '--disable-blink-features=AutomationControlled'
    ]
  });
  const page = await browser.newPage();
  await page.setUserAgent(CHROME_UA);
  await page.setViewport({ width: 1440, height: 3000, deviceScaleFactor: 2 });
  await page.goto(url, {
    waitUntil: 'domcontentloaded',
    timeout: 30000
  });
  await new Promise(resolve => setTimeout(resolve, 2000));

  // Try to expand if needed
  try {
    const buttonSelectors = [
      '.markdown-viewer-expand-button',
      '[data-testid="expand-button"]',
      'button:has-text("查看全文")',
      'button:has-text("继续阅读")',
      '.ccm-card-footer button',
      '.reader-expand-button'
    ];
    for (const selector of buttonSelectors) {
      const button = await page.$(selector);
      if (button) {
        await button.click();
        await new Promise(resolve => setTimeout(resolve, 800));
        break;
      }
    }
  } catch (_) {
    // Ignore
  }

  // Auto scroll
  await page.evaluate(async () => {
    await new Promise((resolve) => {
      let total = 0;
      const distance = 800;
      const timer = setInterval(() => {
        const max = Math.max(
          document.body?.scrollHeight || 0,
          document.documentElement?.scrollHeight || 0
        );
        window.scrollBy(0, distance);
        total += distance;
        if (total >= max) {
          clearInterval(timer);
          resolve();
        }
      }, 120);
    });
  });
  await new Promise(resolve => setTimeout(resolve, 1000));

  const html = await page.content();
  const fullText = await page.evaluate(() => document.body.textContent);
  console.log(`Total text length: ${fullText.length}`);

  // Write full HTML to debug
  fs.writeFileSync('/tmp/feishu_full.html', html);
  console.log('Full HTML saved to /tmp/feishu_full.html');

  // Try to find the main content with JSDOM/Readability manually
  const dom = new JSDOM(html, { url });
  const doc = dom.window.document;

  // Remove noise
  const noiseSelectors = [
    'script', 'style', 'noscript', 'iframe', 'header', 'footer', 'nav',
    '.advertisement', '.ad', '[class*="ad-"]', '[id*="ad-"]',
    '.Modal-wrapper', '.Modal-backdrop', '.signFlowModal'
  ];
  for (const selector of noiseSelectors) {
    doc.querySelectorAll(selector).forEach((node) => node.remove());
  }

  // Try all the selectors manually and pick the biggest one
  const selectors = [
    'article', 'main', '[role="main"]', '.ql-editor', '.docx-editor',
    '[class*="doc-content"]', '[class*="article-content"]', '[class*="Post-RichText"]',
    '.wiki-content', '.doc-content', '[data-wiki-content]', '.braft-output-content',
    '.markdown-body', '.sugar-doc-content', '.contents',
    '.main-content', '.content-container', '#main-content',
    '[class*="content"]'
  ];

  let bestNode = null;
  let bestScore = 0;
  for (const selector of selectors) {
    const nodes = doc.querySelectorAll(selector);
    for (const node of nodes) {
      const text = (node.textContent || '').replace(/\s+/g, ' ').trim();
      const score = text.length;
      if (score > bestScore) {
        bestScore = score;
        bestNode = node;
      }
    }
  }

  console.log(`Best node found: ${bestScore} characters`);

  if (!bestNode || bestScore < 500) {
    // If still nothing, take the whole body minus navigation
    console.log('Falling back to body content');
    bestNode = doc.body;
  }

  const title =
    doc.querySelector('h1')?.textContent?.trim() ||
    doc.querySelector('title')?.textContent?.trim() ||
    '';
  const excerpt = (bestNode.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 200);
  const markdown = htmlToMarkdown(title, '🔗 原文链接：', excerpt, bestNode.innerHTML);

  fs.writeFileSync('/tmp/feishu_full.md', markdown);
  console.log('Full markdown saved to /tmp/feishu_full.md');

  console.log('\n--- First 1000 chars of markdown ---');
  console.log(markdown.slice(0, 1000));
  console.log('--- END ---');

  await browser.close();
})();
