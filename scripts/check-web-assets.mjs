#!/usr/bin/env node
/**
 * ENCOMM web asset smoke check.
 *
 * Fetches the Docker-served home page, discovers every referenced
 * /_next/static asset (CSS, fonts, scripts) straight from the HTML, and
 * fails when any of them is missing, empty, or served with the wrong
 * content type. No build hash is hardcoded — asset names are always
 * discovered from the live page, so this works across rebuilds.
 *
 * Usage:
 *   node scripts/check-web-assets.mjs [baseUrl]   (default http://127.0.0.1:3000)
 *
 * Exit code 0 = every referenced asset served correctly.
 * Exit code 1 = at least one asset is broken.
 */
const baseUrl = (process.argv[2] ?? "http://127.0.0.1:3000").replace(/\/+$/, "");

const failures = [];
const okCounts = { css: 0, font: 0, script: 0 };

function fail(label, detail) {
  failures.push(`FAIL  ${label} — ${detail}`);
}

async function fetchAsset(label, url, { expectType, minBytes }) {
  let response;
  try {
    response = await fetch(url, { signal: AbortSignal.timeout(15_000) });
  } catch (err) {
    fail(label, `request error: ${err.message}`);
    return null;
  }
  if (response.status !== 200) {
    fail(label, `HTTP ${response.status}`);
    return null;
  }
  const bytes = (await response.arrayBuffer()).byteLength;
  if (bytes === 0) {
    fail(label, `empty body (${response.headers.get("content-type") ?? "no content-type"})`);
    return null;
  }
  if (bytes < 200) {
    fail(label, `suspiciously small body (${bytes} bytes)`);
  }
  const type = (response.headers.get("content-type") ?? "").toLowerCase();
  if (expectType && !type.includes(expectType)) {
    fail(label, `content-type "${type}" — expected something including "${expectType}"`);
  }
  return { size: bytes, type };
}

async function main() {
  let html;
  try {
    const res = await fetch(`${baseUrl}/`, { signal: AbortSignal.timeout(15_000) });
    if (res.status !== 200) {
      console.error(`FAIL  GET ${baseUrl}/ → HTTP ${res.status} (expected 200)`);
      process.exit(1);
    }
    html = await res.text();
  } catch (error) {
    console.error(`FAIL  GET ${baseUrl}/ → ${error instanceof Error ? error.message : error}`);
    process.exit(1);
  }

  if (html.length < 500) {
    console.error(`FAIL  home page body is unexpectedly small (${html.length} chars)`);
    process.exit(1);
  }

  // 1) Stylesheets referenced by the page.
  const cssRefs = [...html.matchAll(/href="(\/_next\/static\/css\/[^"]+\.css)"/g)].map((m) => m[1]);
  if (cssRefs.length === 0) {
    console.error("FAIL  no /_next/static/css/… stylesheet found in the home page HTML");
    process.exit(1);
  }
  for (const ref of [...new Set(cssRefs)]) {
    const result = await fetchAsset(`CSS ${ref}`, `${baseUrl}${ref}`, {
      expectType: "text/css",
      contentType: "css",
    });
    if (result) okCounts.css++;
  }

  // 2) Fonts: preloaded in HTML plus any referenced from inside the CSS.
  const fontRefs = [
    ...[...html.matchAll(/href="(\/_next\/static\/media\/[^"]+\.woff2)"/g)].map((m) => m[1]),
  ];
  const cssBodies = [];
  for (const ref of cssRefs) {
    try {
      const res = await fetch(`${baseUrl}${ref}`, { signal: AbortSignal.timeout(15_000) });
      if (res.ok) cssBodies.push(await res.text());
    } catch {
      /* already reported by the CSS pass */
    }
  }
  for (const body of cssBodies) {
    for (const match of body.matchAll(/url\((\/_next\/static\/media\/[^)]+\.woff2)\)/g)) {
      fontRefs.push(match[1]);
    }
  }
  for (const ref of [...new Set(fontRefs)]) {
    const result = await fetchAsset(`FONT ${ref}`, `${baseUrl}${ref}`, {
      expectType: "font",
      contentType: "font",
    });
    if (result) okCounts.font++;
  }

  // 3) JavaScript chunks referenced by the page (the full runtime, not just a single known file).
  const scriptRefs = [...html.matchAll(/src="(\/_next\/static\/chunks\/[^"]+\.js)"/g)].map((m) => m[1]);
  let scriptsChecked = 0;
  for (const ref of [...new Set(scriptRefs)]) {
    const result = await fetchAsset(`SCRIPT ${ref}`, `${baseUrl}${ref}`, {
      expectType: "javascript",
      contentType: "script",
    });
    if (result) {
      okCounts.script++;
      scriptsChecked++;
    }
  }

  if (failures.length === 0) {
    console.log(
      `PASS  ${baseUrl} — ${cssRefs.length} css, ${fontRefs.length} fonts, ` +
        `${scriptsChecked} scripts all reachable (${okCounts.css}/${okCounts.font}/${okCounts.script})`,
    );
    process.exit(0);
  }
  console.error(`SMOKE CHECK FAILED — ${failures.length} problem(s) at ${baseUrl}`);
  for (const line of failures) console.error(line);
  process.exit(1);
}

void main();