// Screenshot capture for the Task Scheduler Optimization Platform.
// Requires the FastAPI backend serving web/dist at http://127.0.0.1:8000
// Usage: node scripts/capture.mjs
import puppeteer from 'puppeteer-core'
import { mkdirSync } from 'fs'
import { fileURLToPath } from 'url'
import { dirname, join } from 'path'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..')
const OUT = join(ROOT, 'screenshots', 'application')
mkdirSync(OUT, { recursive: true })

const BASE = 'http://127.0.0.1:8000'
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe'

const GREEDY = '/?solve=1&engine=greedy&dataset=sample'
const CPSAT = '/?solve=1&engine=cpsat&objective=hybrid&dataset=sample&time_limit_seconds=15'
const COMPARE = '/?solve=1&engine=greedy&dataset=sample&compare=1'
const WHATIF_OPS = encodeURIComponent(JSON.stringify([
  { op: 'set_capacity', resource_id: 'dev3', max_hours_per_day: 4 },
  { op: 'set_deadline', task_id: 'T5', deadline: 1200 },
]))
const WHATIF = `/?solve=1&engine=greedy&dataset=sample&ops=${WHATIF_OPS}`
const ADV = '/?solve=1&engine=greedy&dataset=advanced'

const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: 'new',
  args: ['--window-size=1600,1200', '--hide-scrollbars', '--force-device-scale-factor=1'],
})
const page = await browser.newPage()
await page.setViewport({ width: 1600, height: 1200, deviceScaleFactor: 1 })

async function waitReady(sel = '.taskbar, #runs-panel', ms = 20000) {
  try {
    await page.waitForSelector(sel, { timeout: ms })
  } catch {
    await new Promise(r => setTimeout(r, 4000))
  }
  await new Promise(r => setTimeout(r, 900))
}

async function shot(name, url, mode = 'full', sel) {
  await page.goto(BASE + url, { waitUntil: 'networkidle0', timeout: 30000 })
  await waitReady()
  const path = join(OUT, name)
  if (mode === 'clip' && sel) {
    const el = await page.$(sel)
    if (el) await el.screenshot({ path })
    else await page.screenshot({ path, fullPage: true })
  } else if (mode === 'union' && sel) {
    // union bounding box of comma-separated selectors
    const rects = await page.evaluate((s) => {
      return s.split(',').map(q => {
        const el = document.querySelector(q)
        if (!el) return null
        el.scrollIntoView({ block: 'center' })
        const r = el.getBoundingClientRect()
        return { x: r.x, y: r.y + window.scrollY, w: r.width, h: r.height }
      }).filter(Boolean)
    }, sel)
    if (rects.length) {
      const x = Math.min(...rects.map(r => r.x))
      const y = Math.min(...rects.map(r => r.y))
      const x2 = Math.max(...rects.map(r => r.x + r.w))
      const y2 = Math.max(...rects.map(r => r.y + r.h))
      await page.screenshot({
        path,
        clip: { x, y, width: x2 - x, height: y2 - y },
      })
    } else {
      await page.screenshot({ path, fullPage: true })
    }
  } else {
    await page.screenshot({ path, fullPage: mode === 'full' })
  }
  console.log('saved', name)
}

// 1. dashboard overview (controls + runs, before solving)
await shot('01-dashboard-overview.png', '/', 'full')

// greedy result page -> element shots
await page.goto(BASE + GREEDY, { waitUntil: 'networkidle0' })
await waitReady()
await page.$eval('.kpis', el => el.scrollIntoView()).catch(() => {})
await new Promise(r => setTimeout(r, 400))
await (await page.$('.kpis'))?.screenshot({ path: join(OUT, '02-kpi-cards.png') })
console.log('saved 02-kpi-cards.png')
await (await page.$('#gantt-panel'))?.screenshot({ path: join(OUT, '03-gantt-chart.png') })
console.log('saved 03-gantt-chart.png')
await (await page.$('#resource-analytics'))?.screenshot({ path: join(OUT, '04-resource-analytics.png') })
console.log('saved 04-resource-analytics.png')
await page.screenshot({ path: join(OUT, '05-greedy-result.png'), fullPage: true })
console.log('saved 05-greedy-result.png')

// cpsat result
await shot('06-cpsat-result.png', CPSAT, 'full')

// engine comparison
await shot('07-engine-comparison.png', COMPARE, 'clip', '#engine-compare')

// objective variants: run 3 objectives so runs table shows them, then shoot runs panel
for (const obj of ['min_lateness', 'min_makespan', 'hybrid']) {
  await page.goto(`${BASE}/?solve=1&engine=cpsat&objective=${obj}&dataset=sample&time_limit_seconds=10`,
    { waitUntil: 'networkidle0' })
  await waitReady('.taskbar', 25000)
}
await shot('08-objective-variants.png', '/', 'clip', '#runs-panel')

// what-if scenario
await shot('09-whatif-scenario.png', WHATIF, 'clip', '#diff-panel')

// advanced constraints dataset
await shot('10-advanced-constraints.png', ADV, 'full')

// validation + infeasibility reporting (union of status + unscheduled panels)
await shot('11-validation-results.png', GREEDY, 'union',
  '#solver-status, #unscheduled-panel')

await browser.close()
console.log('done')
