const handle = async (msg) => {
  const tabs = await chrome.tabs.query({});
  const target = tabs.find(t => t.url && t.url.includes('/showcase')) || tabs[0];
  if (!target) return { error: 'no tab' };
  if (msg.cmd === 'set') {
    await chrome.tabs.setZoom(target.id, msg.factor);
    const factor = await chrome.tabs.getZoom(target.id);
    return { tabId: target.id, url: target.url, factor };
  }
  if (msg.cmd === 'get') {
    const factor = await chrome.tabs.getZoom(target.id);
    return { tabId: target.id, url: target.url, factor };
  }
  return { error: 'unknown cmd' };
};
chrome.runtime.onMessageExternal.addListener((msg, sender, sendResponse) => {
  handle(msg).then(sendResponse).catch(e => sendResponse({ error: String(e) }));
  return true;
});
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  handle(msg).then(sendResponse).catch(e => sendResponse({ error: String(e) }));
  return true;
});
