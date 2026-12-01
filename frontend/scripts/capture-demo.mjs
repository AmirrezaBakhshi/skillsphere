const playwrightModule = process.env.PLAYWRIGHT_MODULE ?? "playwright";
const { chromium } = await import(playwrightModule);
import fs from "node:fs/promises";
import path from "node:path";

const baseURL = process.env.DEMO_BASE_URL ?? "http://localhost:3000";
const email = process.env.SKILLSPHERE_DEMO_EMAIL ?? "demo@skillsphere.local";
const password = process.env.SKILLSPHERE_DEMO_PASSWORD;

if (!password) {
  throw new Error("Set SKILLSPHERE_DEMO_PASSWORD before capturing the demo.");
}

const outputDir = path.resolve(process.env.DEMO_OUTPUT_DIR ?? "../docs/demo/screenshots");
await fs.mkdir(outputDir, { recursive: true });

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
page.setDefaultTimeout(20_000);
page.on("pageerror", (error) => console.error("Browser page error:", error.message));
page.on("requestfailed", (request) => console.error("Browser request failed:", request.method(), request.url(), request.failure()?.errorText));
page.on("response", async (response) => {
  if (response.url().includes("/auth/login/") && response.status() >= 400) {
    console.error("Login API response:", response.status(), await response.text().catch(() => "<response body unavailable>"));
  }
});

try {
  await page.goto(`${baseURL}/login`, { waitUntil: "networkidle" });
  await page.getByLabel("Email").fill(email);
  await page.locator("#password").fill(password);
  await page.getByRole("button", { name: "Log in" }).click();

  // Authentication is a client-side request followed by router.push; wait for
  // either the protected route or the form's visible error so failures explain
  // themselves instead of surfacing as an opaque navigation timeout.
  await page.waitForFunction(() => {
    return window.location.pathname === "/dashboard" ||
      Boolean(document.querySelector('[role="alert"]')?.textContent?.trim());
  }, { timeout: 25_000 });

  if (new URL(page.url()).pathname !== "/dashboard") {
    const message = await page.getByRole("alert").textContent().catch(() => null);
    throw new Error(`Demo login did not reach /dashboard. Login form reported: ${message ?? "no visible error"}`);
  }

  await page.getByRole("heading", { name: /Welcome back/ }).waitFor();

  const captures = [
    { route: "/dashboard", file: "01-dashboard.png", ready: () => page.getByText("Your activity, last 14 days").waitFor() },
    { route: "/projects", file: "02-projects.png", ready: () => page.getByRole("heading", { name: "Projects" }).waitFor() },
    { route: "/notifications", file: "03-notifications.png", ready: () => page.getByRole("heading", { name: "Notifications" }).waitFor() },
    {
      route: "/chat",
      file: "04-messages.png",
      ready: async () => {
        await page.getByRole("heading", { name: "Messages" }).waitFor();

        // The chat page intentionally starts with no conversation selected.
        // Select the seeded Alex conversation so the screenshot demonstrates
        // the actual message history instead of an empty conversation pane.
        const conversation = page.getByRole("button", { name: /alex-designs/ });
        await conversation.waitFor({ state: "visible" });
        await conversation.click();
        await page.getByText(
          "That makes sense. I can share a few ideas for the project discovery flow."
        ).waitFor({ state: "visible" });
      },
    },
  ];

  for (const capture of captures) {
    await page.goto(`${baseURL}${capture.route}`, { waitUntil: "networkidle" });
    await capture.ready();
    await page.waitForTimeout(700);
    await page.screenshot({
      path: path.join(outputDir, capture.file),
      fullPage: true,
      animations: "disabled",
    });
    console.log(`Captured ${capture.route}`);
  }
} finally {
  await browser.close();
}
