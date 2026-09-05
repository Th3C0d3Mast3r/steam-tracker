const API_BASE = "http://127.0.0.1:8000";
const REFRESH_ALARM = "steam-tracker-refresh";
const REFRESH_PERIOD_MINUTES = 60;

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create(REFRESH_ALARM, { periodInMinutes: REFRESH_PERIOD_MINUTES });
});

chrome.runtime.onStartup.addListener(() => {
  chrome.alarms.create(REFRESH_ALARM, { periodInMinutes: REFRESH_PERIOD_MINUTES });
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === REFRESH_ALARM) refreshTrackedGames();
});

async function refreshTrackedGames() {
  const { trackedGames = [] } = await chrome.storage.local.get("trackedGames");
  if (trackedGames.length === 0) return;

  const refreshedGames = [];
  for (const game of trackedGames) {
    try {
      const response = await fetch(`${API_BASE}/api/game/${game.appid}`);
      if (!response.ok) continue;

      const updated = await response.json();
      if (updated.price === null) continue;

      const previousPrice = game.current_price;
      const refreshedGame = {
        ...game,
        current_price: updated.price,
        original_price: updated.original_price,
        discount: updated.discount,
        currency: updated.currency || game.currency
      };
      refreshedGames.push(refreshedGame);

      if (previousPrice !== null && updated.price < previousPrice) {
        await showPriceDropNotification(refreshedGame, previousPrice, updated.price);
      }
    } catch (error) {
      console.error(`Failed to refresh appid ${game.appid}:`, error);
    }
  }

  if (refreshedGames.length > 0) {
    const refreshedById = new Map(refreshedGames.map((game) => [game.appid, game]));
    const mergedGames = trackedGames.map((game) => refreshedById.get(game.appid) || game);
    await chrome.storage.local.set({ trackedGames: mergedGames });
  }
}

async function showPriceDropNotification(game, previousPrice, currentPrice) {
  await chrome.notifications.create(`price-drop-${game.appid}-${Date.now()}`, {
    type: "basic",
    iconUrl: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAQAAAC1+jfqAAAAK0lEQVR42mNkYGD4z0AEYBxVSFJgYGBgYGBg+M+ABQxkYGBgAAAAD//wMAH8QCBQW8z2UAAAAASUVORK5CYII=",
    title: `${game.name} price dropped`,
    message: `${formatPrice(previousPrice, game.currency)} -> ${formatPrice(currentPrice, game.currency)}`
  });
}

function formatPrice(price, currency) {
  return `${Number(price).toFixed(2)} ${currency}`;
}
