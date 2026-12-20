// Tells a page that the app went to the background or came back, as switching apps on a phone does. A headless browser
// never hides a page, so the page is told through `document.visibilityState` and a `visibilitychange` event. Only the
// page's own code sees this: the service worker still reads the page as visible (see `redeploy`'s `workerSeesHidden`).
export async function setVisibility(page, state) {
  await page.evaluate((value) => {
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => value })
    document.dispatchEvent(new Event('visibilitychange'))
  }, state)
  await page.waitForTimeout(300)
}
