import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({ executablePath: process.env.CHROME });
try {
  for (const width of [1440, 390, 800, 1024, 320, 768, 1280]) {
    const locale = [320, 1024, 1280].includes(width) ? "en" : "fr";
    const ctx = await browser.newContext({
      locale,
      viewport: { width, height: 960 },
      reducedMotion: "reduce",
    });
    const page = await ctx.newPage();
    await page.goto(process.env.URL || "http://localhost:4368/");
    await page.waitForURL("**/" + locale + "/");
    await page.waitForLoadState("networkidle");
    await page.evaluate(async () => {
      await Promise.all(
        [...document.images].map((image) => {
          image.loading = "eager";
          return image.decode();
        }),
      );
    });
    assert.equal(await page.locator("#films video").count(), 4);
    const publications = page.locator("#publications");
    const papers = publications.locator(".paper");
    const visible = publications.locator(".paper:visible");
    assert.equal(await visible.count(), Math.min(4, await papers.count()));
    await publications.getByRole("button").click();
    assert.equal(await visible.count(), await papers.count());
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      width,
    );
    const search = publications.getByRole("searchbox");
    await search.fill("unmatched-query-0000000000");
    assert.equal(await visible.count(), 0);
    await search.fill("");
    const year = await papers.first().getAttribute("data-year");
    const type = await papers.first().getAttribute("data-type");
    await publications.locator("select").first().selectOption(year);
    await publications.locator("select").last().selectOption(type);
    assert.equal(
      await visible.count(),
      await publications
        .locator(`.paper[data-year="${year}"][data-type="${type}"]`)
        .count(),
    );
    await publications.getByRole("button").click();
    assert.equal(await visible.count(), Math.min(4, await papers.count()));
    if (process.env.SHOTS)
      await page.screenshot({
        path: "/tmp/feel" + width + ".png",
        fullPage: true,
      });
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      width,
    );
    await page.click('[data-step="1"]');
    assert.equal(
      await page.locator(".scene img:visible").getAttribute("src"),
      "/downtown.webp",
    );
    await page.click(".actions a:first-child");
    await page.waitForURL("**/#start");
    assert.equal(
      await page.locator("#start a").first().getAttribute("href"),
      "https://docs.feelpp.org/user/latest/install/start.html",
    );
    await page.locator(".brand").first().click();
    if (width <= 1020) await page.click(".menu");
    await page.click('nav a[href="#news"]');
    const stories = page.locator("#news .story");
    const total = await stories.count();
    assert.equal(
      await page.locator("#news .story:visible").count(),
      Math.min(total, 5),
    );
    if (total > 5) await page.click("#news summary");
    assert.equal(await page.locator("#news .story:visible").count(), total);
    const urls = await stories.evaluateAll((rows) =>
      rows.map((row) => row.href),
    );
    assert.equal(new Set(urls).size, total);
    assert.ok(urls.some((url) => url.startsWith("https://github.com/")));
    assert.ok(
      urls.every(
        (url) =>
          !url.includes("feelpp.org/") &&
          !url.includes("cemosis.fr/" + locale + "/discussions/"),
      ),
    );
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      width,
    );
    await page.click(".language");
    await page.waitForURL("**/" + (locale === "fr" ? "en" : "fr") + "/#news");
    if ([390, 1280].includes(width)) {
      const { violations } = await new AxeBuilder({ page }).analyze();
      console.log(
        width,
        violations.map((v) => [v.id, v.nodes[0].target]),
      );
      assert.equal(violations.length, 0);
    }
    await ctx.close();
  }
} finally {
  await browser.close();
}
