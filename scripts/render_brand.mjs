/** Rasterize the two social cards and the browser icons from their editable SVGs. */
import { chromium } from '@playwright/test';
import { readFile, writeFile } from 'node:fs/promises';

const assets = new URL('../site/assets/', import.meta.url);
const weights = [400, 500, 700];
const faces = await Promise.all(weights.map(async weight => {
  const font = await readFile(new URL(`dm-sans-latin-${weight}-normal.woff2`, assets));
  return `@font-face { font-family: "DM Sans"; font-weight: ${weight}; src: url(data:font/woff2;base64,${font.toString('base64')}) format("woff2") }`;
}));

const browser = await chromium.launch({ headless: true });
try {
  const page = await browser.newPage({ deviceScaleFactor: 1, offline: true });
  for (const [source, target, width, height] of [
    ['social-card', 'social-card', 1200, 630],
    ['social-card-en', 'social-card-en', 1200, 630],
    ['favicon', 'favicon-32', 32, 32],
    ['favicon', 'apple-touch-icon', 180, 180],
  ]) {
    const svg = await readFile(new URL(source + '.svg', assets), 'utf8');
    await page.setViewportSize({ width, height });
    await page.setContent(`<!doctype html><meta charset="UTF-8"><style>
      ${faces.join('\n')}
      html, body, body > svg { margin: 0; width: 100%; height: 100%; display: block; overflow: hidden }
    </style><body>${svg}</body>`);
    await page.evaluate(async ({ weights, target }) => {
      for (const weight of weights) {
        const font = await document.fonts.load(`${weight} 16px "DM Sans"`);
        if (!font.length) throw Error('DM Sans failed to load');
      }
      await document.fonts.ready;
      if (target === 'apple-touch-icon') {
        // iOS applies its own corner mask to an opaque image.
        const background = document.querySelector('svg > rect');
        if (background) document.body.style.backgroundColor = getComputedStyle(background).fill;
      }
    }, { weights, target });
    const png = await page.screenshot({ omitBackground: target === 'favicon-32' });
    await writeFile(new URL(target + '.png', assets), png);
    console.log(`${target}.png · ${width} × ${height}`);
  }
} finally {
  await browser.close();
}
