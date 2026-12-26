/// <reference types="node" />
/** Starts the installed Chrome with a real GPU context. Shared by the end-to-end checks and the screenshot script. */
import { chromium, type Browser, type Page } from 'playwright-core'

const base = (): string => process.env.APP_URL ?? "http://localhost:5180/"
export const launch = (): Promise<Browser> => chromium.launch({ channel: 'chrome', headless: true, ignoreDefaultArgs: ['--disable-breakpad'], args: [`--crash-dumps-dir=${process.cwd()}/build/app/crash`, '--enable-gpu', '--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required'] })

export async function open(b: Browser, o: { size?: [number, number]; query?: string; hash?: string; seen?: boolean; touch?: boolean; reduced?: boolean } = {}): Promise<{ page: Page; errors: string[] }> {
  const [width, height] = o.size ?? [1440, 900]
  const c = await b.newContext({ viewport: { width, height }, hasTouch: !!o.touch, isMobile: !!o.touch, reducedMotion: o.reduced ? 'reduce' : 'no-preference', acceptDownloads: true })
  await c.grantPermissions(['clipboard-read', 'clipboard-write']).catch(() => {})
  if (o.seen !== false) await c.addInitScript(() => { try { localStorage.setItem('jacquard.seen', 'true') } catch { /* */ } })
  const page = await c.newPage()
  const errors: string[] = []
  page.on('pageerror', e => errors.push(String(e)))
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
  await page.goto(`${base()}${o.query ?? ''}${o.hash ?? ''}`)
  await page.waitForFunction(() => 'jacquard' in window, null, { timeout: 90_000 })
  await page.waitForFunction(() => !document.getElementById('curtain'), null, { timeout: 10_000 })
  return { page, errors }
}
