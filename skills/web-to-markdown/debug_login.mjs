#!/usr/bin/env node
import puppeteer from 'puppeteer-extra';
import StealthPlugin from 'puppeteer-extra-plugin-stealth';
import AnonymizeUAPlugin from 'puppeteer-extra-plugin-anonymize-ua';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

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

(async () => {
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
  await page.setViewport({ width: 1440, height: 2200, deviceScaleFactor: 2 });
  await page.goto('https://waytoagi.feishu.cn/wiki/VKuaw7GETi9J5Mkx3mncDrQCnke', {
    waitUntil: 'domcontentloaded',
    timeout: 30000
  });
  await new Promise(resolve => setTimeout(resolve, 2000));

  const contentLength = await page.evaluate(() => document.body.textContent.length);
  const html = await page.content();
  const hasLoginText = html.includes('退出登录') || html.includes('退出') || html.includes('我的空间');
  const textPreview = await page.evaluate(() => {
    const text = document.body.textContent.slice(0, 1000);
    return text;
  });

  console.log(JSON.stringify({ contentLength, hasLoginText, textPreview }, null, 2));

  // Save screenshot to see what we get
  await page.screenshot({ path: '/tmp/feishu_debug.png', fullPage: true });
  console.log('Screenshot saved to /tmp/feishu_debug.png');

  await browser.close();
})();
