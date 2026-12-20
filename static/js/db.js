/**
 * Server-backed storage for the current browser account.
 */
class SteamTrackerDB {
  constructor() {
    this.userIdKey = "steam-tracker-user-id";
    this.userId = null;
    this.apiBase = window.location.protocol === "chrome-extension:"
      ? "http://127.0.0.1:8000"
      : "";
  }

  async init() {
    if (this.userId) return;

    this.userId = localStorage.getItem(this.userIdKey);
    if (!this.userId) {
      const bytes = new Uint8Array(32);
      crypto.getRandomValues(bytes);
      this.userId = Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
      localStorage.setItem(this.userIdKey, this.userId);
    }
  }

  async request(path, options = {}) {
    await this.init();
    const headers = {
      "X-User-ID": this.userId,
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(options.headers || {})
    };
    const response = await fetch(`${this.apiBase}${path}`, { ...options, headers });
    if (!response.ok) {
      let detail = await response.text();
      try { detail = JSON.parse(detail).detail || detail; } catch (_) { /* plain text */ }
      throw new Error(detail || `Request failed with status ${response.status}`);
    }
    return response.status === 204 ? null : response.json();
  }

  async getAllGames() {
    return this.request("/api/tracked-games");
  }

  async addGame(gameData, targetPrice) {
    const dateAdded = new Date().toISOString();
    const trackedGame = {
      appid: Number(gameData.appid),
      name: gameData.name,
      url: gameData.url,
      image: gameData.image,
      target_price: parseFloat(targetPrice) || 0,
      current_price: gameData.price !== null ? parseFloat(gameData.price) : null,
      original_price: gameData.original_price !== null ? parseFloat(gameData.original_price) : null,
      discount: gameData.discount || 0,
      currency: gameData.currency || "INR",
      release_date: gameData.release_date || null,
      review_summary: gameData.review_summary || null,
      date_added: dateAdded
    };
    return this.request("/api/tracked-games", {
      method: "POST",
      body: JSON.stringify(trackedGame)
    });
  }

  async updateGame(trackedGame) {
    return this.request(`/api/tracked-games/${Number(trackedGame.appid)}`, {
      method: "PATCH",
      body: JSON.stringify(trackedGame)
    });
  }

  async removeGame(appid) {
    await this.request(`/api/tracked-games/${Number(appid)}`, { method: "DELETE" });
    return true;
  }

  async logPriceHistory(appid, price, originalPrice = null, discount = 0) {
    return this.request(`/api/tracked-games/${Number(appid)}/history`, {
      method: "POST",
      body: JSON.stringify({
        appid: Number(appid),
        price: parseFloat(price),
        original_price: originalPrice !== null ? parseFloat(originalPrice) : null,
        discount: Number(discount),
        timestamp: new Date().toISOString()
      })
    });
  }

  async getPriceHistory(appid) {
    return this.request(`/api/tracked-games/${Number(appid)}/history`);
  }

  async refreshPrices() {
    return this.request("/api/tracked-games/refresh", { method: "POST" });
  }

  async getStatus() {
    return this.request("/api/status");
  }

  async getTelegram() {
    return this.request("/api/telegram");
  }

  async createTelegramLink() {
    return this.request("/api/telegram/link", { method: "POST" });
  }

  async sendTelegramTest() {
    return this.request("/api/telegram/test", { method: "POST" });
  }

  async unlinkTelegram() {
    return this.request("/api/telegram", { method: "DELETE" });
  }

  async exportData() {
    return {
      version: 2,
      exported_at: new Date().toISOString(),
      tracked_games: await this.getAllGames(),
      price_history: await this.request("/api/price-history")
    };
  }

  async importData(data) {
    if (!data || !Array.isArray(data.tracked_games)) {
      throw new Error("Invalid import data format.");
    }
    await this.request("/api/data/import", {
      method: "POST",
      body: JSON.stringify({
        tracked_games: data.tracked_games,
        price_history: Array.isArray(data.price_history) ? data.price_history : []
      })
    });
    return true;
  }
}

const db = new SteamTrackerDB();
