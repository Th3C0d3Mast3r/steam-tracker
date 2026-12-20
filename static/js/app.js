/**
 * Steam Tracker - UI controller.
 */

document.addEventListener("DOMContentLoaded", async () => {
  const apiBase = window.location.protocol === "chrome-extension:" ? "http://127.0.0.1:8000" : "";

  const $ = (id) => document.getElementById(id);
  const ICONS = {
    history: '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M4 19h16M6 15l4-5 3 3 5-6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    edit: '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M5 19h3l10-10-3-3L5 16v3z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>',
    remove: '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
  };

  let trackedGames = [];
  let currentFilter = "all";
  let currentSort = "closest";
  let searchDebounce = null;
  let searchSeq = 0;
  let historyChartData = null;
  let editingGame = null;
  let telegramState = null;
  let linkCode = null;
  let linkPoll = null;

  const gamesList = $("gamesList");
  const emptyState = $("emptyState");
  const filterEmpty = $("filterEmpty");
  const searchModal = $("searchModal");
  const searchInput = $("searchInput");
  const searchResults = $("searchResultsList");
  const editTargetModal = $("editTargetModal");
  const editTargetInput = $("editTargetInput");
  const historyModal = $("historyModal");
  const btnRefreshAll = $("btnRefreshAll");
  const telegramPanel = $("telegramPanel");

  try {
    await db.init();
  } catch (err) {
    showToast("Couldn't set up storage in this browser.", "error");
  }

  // ---------- Wiring ----------

  document.querySelectorAll(".seg").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".seg").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", String(b === btn));
      });
      currentFilter = btn.dataset.filter;
      renderGames();
    });
  });

  $("sortSelect").addEventListener("change", (e) => {
    currentSort = e.target.value;
    renderGames();
  });

  const openSearch = () => {
    searchInput.value = "";
    searchResults.innerHTML = `<p class="results-note">Type a game's name to see its current Steam price.</p>`;
    searchModal.showModal();
    searchInput.focus();
  };
  $("btnOpenSearch").addEventListener("click", openSearch);
  document.querySelectorAll("[data-open-search]").forEach((b) => b.addEventListener("click", openSearch));

  document.querySelectorAll("dialog").forEach((dialog) => {
    dialog.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => dialog.close()));
    dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });
  });

  searchInput.addEventListener("input", () => {
    const query = searchInput.value.trim();
    clearTimeout(searchDebounce);
    if (query.length < 2) {
      searchResults.innerHTML = `<p class="results-note">Type at least two letters.</p>`;
      return;
    }
    searchResults.innerHTML = `<p class="results-note"><span class="waiting"><span class="spin"></span>Searching Steam…</span></p>`;
    searchDebounce = setTimeout(() => performSearch(query), 300);
  });

  $("formEditTarget").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!editingGame) return;
    const value = parseFloat(editTargetInput.value);
    if (!Number.isFinite(value) || value < 0) {
      showToast("Enter a price of 0 or more.", "error");
      return;
    }
    try {
      await db.updateGame({ ...editingGame, target_price: value });
      editTargetModal.close();
      showToast(`Target saved for ${editingGame.name}`);
      await loadGames();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  btnRefreshAll.addEventListener("click", async () => {
    if (trackedGames.length === 0) {
      showToast("Add a game first.");
      return;
    }
    btnRefreshAll.disabled = true;
    btnRefreshAll.innerHTML = `<span class="spin"></span>Checking ${trackedGames.length} game${trackedGames.length === 1 ? "" : "s"}…`;
    try {
      const result = await db.refreshPrices();
      const parts = [`Checked ${result.updated} of ${result.checked}`];
      if (result.alerts) parts.push(`${result.alerts} Telegram alert${result.alerts === 1 ? "" : "s"} sent`);
      if (result.failed) parts.push(`${result.failed} couldn't be reached`);
      showToast(parts.join(". ") + ".");
      await loadGames();
    } catch (err) {
      showToast(`Price check failed: ${err.message}`, "error");
    } finally {
      btnRefreshAll.disabled = false;
      btnRefreshAll.textContent = "Check prices now";
    }
  });

  $("btnExportData").addEventListener("click", async () => {
    try {
      const data = await db.exportData();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `steam-tracker-backup-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      showToast("Backup downloaded.");
    } catch (err) {
      showToast(`Backup failed: ${err.message}`, "error");
    }
  });

  const fileImportInput = $("fileImportInput");
  $("btnImportData").addEventListener("click", () => fileImportInput.click());
  fileImportInput.addEventListener("change", async () => {
    const file = fileImportInput.files[0];
    if (!file) return;
    try {
      await db.importData(JSON.parse(await file.text()));
      showToast("Backup restored.");
      await loadGames();
    } catch (err) {
      showToast(`Couldn't restore that file: ${err.message}`, "error");
    }
    fileImportInput.value = "";
  });

  window.addEventListener("resize", drawPriceHistory);

  // Theme: follows the system until the person picks one.
  const btnTheme = $("btnTheme");
  const syncThemeButton = () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    btnTheme.setAttribute("aria-label", `Switch to ${next} theme`);
  };
  const setTheme = (theme, remember) => {
    document.documentElement.dataset.theme = theme;
    if (remember) localStorage.setItem("steam-tracker-theme", theme);
    syncThemeButton();
    drawPriceHistory();
  };
  btnTheme.addEventListener("click", () => {
    setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark", true);
  });
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", (e) => {
    if (!localStorage.getItem("steam-tracker-theme")) setTheme(e.matches ? "dark" : "light", false);
  });
  syncThemeButton();

  await Promise.all([loadGames(), loadStatus(), loadTelegram()]);
  setInterval(loadStatus, 60_000);

  // ---------- Games ----------

  async function loadGames() {
    try {
      trackedGames = await db.getAllGames();
    } catch (err) {
      trackedGames = [];
      showToast(`Couldn't load your games: ${err.message}`, "error");
    }
    renderSummary();
    renderGames();
  }

  function isMet(g) {
    return g.current_price !== null && g.target_price > 0 && g.current_price <= g.target_price;
  }

  function renderSummary() {
    const total = trackedGames.length;
    const met = trackedGames.filter(isMet).length;
    const onSale = trackedGames.filter((g) => g.discount > 0).length;
    const h = $("summaryHeadline");

    if (total === 0) h.textContent = "Pick a game, name your price, and we'll watch Steam for you.";
    else if (met === total) h.textContent = total === 1 ? "Your game is at or below your target." : `All ${total} games are at or below your target.`;
    else if (met > 0) h.textContent = `${met} of ${total} games ${met === 1 ? "is" : "are"} at or below your target.`;
    else if (onSale > 0) h.textContent = `Nothing has hit your target yet, but ${onSale} of ${total} ${onSale === 1 ? "is" : "are"} on sale.`;
    else h.textContent = `Nothing has hit your target yet. Watching ${total} game${total === 1 ? "" : "s"}.`;

    document.querySelector('[data-count="all"]').textContent = total;
    document.querySelector('[data-count="target_met"]').textContent = met;
    document.querySelector('[data-count="on_sale"]').textContent = onSale;
    btnRefreshAll.hidden = total === 0;
  }

  function renderGames() {
    let list = [...trackedGames];
    if (currentFilter === "target_met") list = list.filter(isMet);
    if (currentFilter === "on_sale") list = list.filter((g) => g.discount > 0);

    const ratio = (g) => (g.current_price === null || !g.target_price ? Infinity : g.current_price / g.target_price);
    list.sort((a, b) => {
      switch (currentSort) {
        case "closest": return ratio(a) - ratio(b);
        case "discount_desc": return b.discount - a.discount;
        case "price_asc": return (a.current_price ?? Infinity) - (b.current_price ?? Infinity);
        case "price_desc": return (b.current_price ?? -1) - (a.current_price ?? -1);
        case "title_asc": return a.name.localeCompare(b.name);
        case "date_added": return new Date(b.date_added) - new Date(a.date_added);
        default: return 0;
      }
    });

    gamesList.innerHTML = "";
    emptyState.hidden = trackedGames.length !== 0;
    filterEmpty.hidden = trackedGames.length === 0 || list.length !== 0;
    document.querySelector(".list-controls").hidden = trackedGames.length === 0;
    list.forEach((game) => gamesList.appendChild(createRow(game)));
  }

  function createRow(game) {
    const li = document.createElement("li");
    const met = isMet(game);
    li.className = `game${met ? " met" : ""}`;

    const price = game.current_price;
    const hasWas = game.discount > 0 && game.original_price;
    const meta = [game.review_summary && game.review_summary.split("|")[0].trim(), game.release_date]
      .filter(Boolean).join(", ");

    let label = "No target set";
    let fill = 0;
    if (game.target_price > 0 && price !== null) {
      fill = Math.min(100, (game.target_price / Math.max(price, 0.01)) * 100);
      const gap = price - game.target_price;
      label = gap <= 0
        ? (gap === 0 ? "Right at target" : `${money(-gap, game.currency)} under target`)
        : `${money(gap, game.currency)} to go`;
    } else if (price === null) {
      label = "Price unavailable";
    }

    li.innerHTML = `
      <div class="game-art"><img src="${escapeAttr(game.image)}" alt="" loading="lazy" /></div>
      <div class="game-info">
        <a class="game-name" href="${escapeAttr(game.url)}" target="_blank" rel="noopener" title="${escapeAttr(game.name)}">${escapeHtml(game.name)}</a>
        ${meta ? `<div class="game-meta">${escapeHtml(meta)}</div>` : ""}
      </div>
      <div class="game-price">
        <span class="price-now">${price === null ? "N/A" : price === 0 ? "Free" : money(price, game.currency)}</span>
        ${hasWas ? `<span class="price-was"><s>${money(game.original_price, game.currency)}</s><span class="price-off">−${game.discount}%</span></span>` : ""}
      </div>
      <div class="target">
        <div class="target-label"><strong>${label}</strong><span>Target ${money(game.target_price, game.currency)}</span></div>
        <div class="track" role="img" aria-label="${escapeAttr(label)}"><div class="track-fill" style="width:${fill}%"></div><div class="track-goal"></div></div>
      </div>
      <div class="game-actions">
        <button class="icon-btn" data-act="history" title="Price history" aria-label="Price history for ${escapeAttr(game.name)}">${ICONS.history}</button>
        <button class="icon-btn" data-act="edit" title="Change target" aria-label="Change target for ${escapeAttr(game.name)}">${ICONS.edit}</button>
        <button class="icon-btn danger" data-act="remove" title="Remove" aria-label="Remove ${escapeAttr(game.name)}">${ICONS.remove}</button>
      </div>`;

    li.querySelector("img").addEventListener("error", (e) => { e.target.remove(); }, { once: true });
    li.querySelector('[data-act="history"]').addEventListener("click", () => openHistory(game));
    li.querySelector('[data-act="edit"]').addEventListener("click", () => openEditTarget(game));

    const removeBtn = li.querySelector('[data-act="remove"]');
    let armed = null;
    removeBtn.addEventListener("click", async () => {
      if (!armed) {
        // First click arms the button; a second click within 3s removes.
        removeBtn.classList.replace("icon-btn", "btn");
        removeBtn.classList.add("btn-quiet", "btn-small");
        removeBtn.textContent = "Remove?";
        armed = setTimeout(() => {
          armed = null;
          removeBtn.className = "icon-btn danger";
          removeBtn.innerHTML = ICONS.remove;
        }, 3000);
        return;
      }
      clearTimeout(armed);
      try {
        await db.removeGame(game.appid);
        showToast(`Removed ${game.name}`);
        await loadGames();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
    return li;
  }

  // ---------- Search ----------

  async function performSearch(query) {
    const seq = ++searchSeq;
    try {
      const res = await fetch(`${apiBase}/api/search?q=${encodeURIComponent(query)}&limit=10`);
      if (!res.ok) throw new Error();
      const results = await res.json();
      if (seq !== searchSeq) return;
      searchResults.innerHTML = "";
      if (results.length === 0) {
        searchResults.innerHTML = `<p class="results-note">No Steam games match “${escapeHtml(query)}”.</p>`;
        return;
      }
      results.forEach((item) => searchResults.appendChild(createResult(item)));
    } catch (_) {
      if (seq !== searchSeq) return;
      searchResults.innerHTML = `<p class="results-note">Steam didn't respond. Check your connection and try again.</p>`;
    }
  }

  function createResult(item) {
    const row = document.createElement("div");
    row.className = "result";
    const tracked = trackedGames.some((g) => g.appid === item.appid);
    const price = item.price === null ? "Price unavailable" : item.price === 0 ? "Free" : money(item.price, item.currency);
    const sale = item.discount > 0 ? ` <s>${money(item.original_price, item.currency)}</s> <span class="price-off">−${item.discount}%</span>` : "";

    row.innerHTML = `
      <img src="${escapeAttr(item.image)}" alt="" loading="lazy" />
      <div>
        <div class="result-name" title="${escapeAttr(item.name)}">${escapeHtml(item.name)}</div>
        <div class="result-price">${price}${sale}</div>
      </div>
      ${tracked ? `<span class="result-done">On your list</span>` : `<button class="btn btn-quiet btn-small" type="button">Track</button>`}`;

    if (!tracked) {
      row.querySelector("button").addEventListener("click", () => {
        const suggested = item.price ? Math.floor(item.price * 0.75) : 0;
        const slot = document.createElement("form");
        slot.className = "result-track";
        slot.innerHTML = `
          <span class="money-input small"><span>${symbolFor(item.currency)}</span><input type="number" min="0" step="1" value="${suggested}" aria-label="Target price" required /></span>
          <button class="btn btn-primary btn-small" type="submit">Add</button>`;
        row.querySelector("button").replaceWith(slot);
        const input = slot.querySelector("input");
        input.focus();
        input.select();
        slot.addEventListener("submit", async (e) => {
          e.preventDefault();
          const target = parseFloat(input.value);
          if (!Number.isFinite(target) || target < 0) return;
          slot.querySelector("button").disabled = true;
          try {
            await db.addGame(item, target);
            slot.outerHTML = `<span class="result-done">Added</span>`;
            showToast(`Added ${item.name}`);
            await loadGames();
          } catch (err) {
            slot.querySelector("button").disabled = false;
            showToast(err.message, "error");
          }
        });
      });
    }
    return row;
  }

  // ---------- Target & history ----------

  function openEditTarget(game) {
    editingGame = game;
    $("editTargetGameTitle").textContent = game.current_price !== null
      ? `${game.name} costs ${money(game.current_price, game.currency)} right now.`
      : game.name;
    $("editTargetSymbol").textContent = symbolFor(game.currency);
    editTargetInput.value = game.target_price;
    editTargetModal.showModal();
    editTargetInput.select();
  }

  async function openHistory(game) {
    $("historyGameTitle").textContent = game.name;
    $("historyFacts").textContent = "";
    historyChartData = null;
    historyModal.showModal();

    let records = [];
    try {
      records = await db.getPriceHistory(game.appid);
    } catch (err) {
      showToast(err.message, "error");
    }
    const points = records.filter((r) => Number.isFinite(Number(r.price)));
    $("historyEmptyState").hidden = points.length !== 0;
    $("historyChartWrap").hidden = points.length === 0;
    if (!points.length) return;

    const values = points.map((r) => Number(r.price));
    const low = Math.min(...values);
    const high = Math.max(...values);
    $("historyFacts").textContent = low === high
      ? `${money(low, game.currency)} at every check since ${shortDate(points[0].timestamp)}.`
      : `Lowest recorded ${money(low, game.currency)}, highest ${money(high, game.currency)}, since ${shortDate(points[0].timestamp)}.`;

    historyChartData = { game, points };
    requestAnimationFrame(drawPriceHistory);
  }

  function drawPriceHistory() {
    if (!historyChartData || !historyModal.open) return;
    const { game, points } = historyChartData;
    const canvas = $("historyCanvas");
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);

    const css = getComputedStyle(document.documentElement);
    const color = (name) => css.getPropertyValue(name).trim();
    const ink = color("--ink"), muted = color("--muted"), line = color("--line-soft"), deal = color("--deal");

    const times = points.map((p) => new Date(p.timestamp).getTime());
    const now = Date.now();
    const t0 = times[0];
    const t1 = Math.max(now, t0 + 1);
    const values = points.map((p) => Number(p.price));
    const target = game.target_price || 0;
    let max = Math.max(...values, target);
    let min = Math.min(...values, target > 0 ? target : Infinity);
    const pad = Math.max((max - min) * 0.12, max * 0.05, 1);
    max += pad; min = Math.max(0, min - pad);

    const L = 72, R = 12, T = 12, B = 28;
    const pw = width - L - R, ph = height - T - B;
    const x = (t) => L + ((t - t0) / (t1 - t0)) * pw;
    const y = (v) => T + ((max - v) / (max - min)) * ph;

    ctx.font = `12px ${css.getPropertyValue("--font")}`;
    ctx.textBaseline = "middle";
    ctx.lineWidth = 1;
    for (let i = 0; i <= 3; i++) {
      const v = max - ((max - min) * i) / 3;
      ctx.strokeStyle = line;
      ctx.beginPath(); ctx.moveTo(L, Math.round(y(v)) + 0.5); ctx.lineTo(width - R, Math.round(y(v)) + 0.5); ctx.stroke();
      ctx.fillStyle = muted;
      ctx.textAlign = "right";
      ctx.fillText(money(v, game.currency, 0), L - 10, y(v));
    }

    if (target > 0) {
      ctx.strokeStyle = deal;
      ctx.setLineDash([4, 4]);
      ctx.beginPath(); ctx.moveTo(L, y(target)); ctx.lineTo(width - R, y(target)); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = deal;
      ctx.textAlign = "right";
      ctx.fillText("Target", width - R, y(target) - 10);
    }

    // Prices hold until the next observation, so draw steps rather than slopes.
    ctx.strokeStyle = ink;
    ctx.lineWidth = 2;
    ctx.lineJoin = "round";
    ctx.beginPath();
    points.forEach((p, i) => {
      const px = x(times[i]), py = y(values[i]);
      if (i === 0) ctx.moveTo(px, py);
      else { ctx.lineTo(px, y(values[i - 1])); ctx.lineTo(px, py); }
    });
    ctx.lineTo(x(t1), y(values[values.length - 1]));
    ctx.stroke();

    ctx.fillStyle = ink;
    points.forEach((p, i) => { ctx.beginPath(); ctx.arc(x(times[i]), y(values[i]), 3, 0, Math.PI * 2); ctx.fill(); });

    ctx.fillStyle = muted;
    ctx.textBaseline = "alphabetic";
    ctx.textAlign = "left";
    ctx.fillText(shortDate(t0), L, height - 6);
    ctx.textAlign = "right";
    ctx.fillText("Now", width - R, height - 6);
  }

  // ---------- Scheduler status ----------

  async function loadStatus() {
    const el = $("checkStatus");
    try {
      const { scheduler, version } = await db.getStatus();
      const chip = $("versionChip");
      if (version) { chip.textContent = `v${version}`; chip.hidden = false; }
      if (scheduler.running) el.textContent = "Checking Steam prices now…";
      else if (!scheduler.last_run_at) el.textContent = `Prices are checked automatically every ${hours(scheduler.interval_hours)}.`;
      else {
        const next = new Date(scheduler.next_run_at).getTime() - Date.now();
        el.textContent = `Last checked ${relative(Date.now() - new Date(scheduler.last_run_at).getTime())} ago. ` +
          (next > 60_000 ? `Next check in ${relative(next)}.` : "Next check is starting soon.");
      }
    } catch (_) {
      el.textContent = "";
    }
  }

  // ---------- Telegram ----------

  async function loadTelegram() {
    try {
      telegramState = await db.getTelegram();
    } catch (_) {
      telegramState = { enabled: false, linked: false };
    }
    if (telegramState.linked) stopLinkPolling();
    renderTelegram();
  }

  function renderTelegram() {
    const s = telegramState;
    const pill = $("telegramPill");
    pill.hidden = !s.enabled;
    pill.textContent = s.linked ? "Telegram alerts on" : "Telegram alerts off";
    pill.classList.toggle("on", s.linked);

    if (!s.enabled) {
      telegramPanel.innerHTML = `<p class="muted">Telegram alerts aren't switched on for this server yet. Whoever runs it needs to set <code>TELEGRAM_BOT_TOKEN</code>.</p>`;
      return;
    }

    if (s.linked) {
      telegramPanel.innerHTML = `
        <p class="linked-line">Connected${s.username ? ` as ${escapeHtml(s.username.startsWith("@") ? s.username : "@" + s.username)}` : ""}</p>
        <p class="muted">You'll get a message whenever a game on this list drops in price. Send <strong>/list</strong> to the bot to see your games.</p>
        <div class="row-actions">
          <button class="btn btn-quiet btn-small" id="tgTest" type="button">Send a test message</button>
          <button class="link-btn danger" id="tgUnlink" type="button">Disconnect</button>
        </div>`;
      $("tgTest").addEventListener("click", async (e) => {
        e.target.disabled = true;
        try { await db.sendTelegramTest(); showToast("Test message sent. Check Telegram."); }
        catch (err) { showToast(err.message, "error"); }
        e.target.disabled = false;
      });
      $("tgUnlink").addEventListener("click", async () => {
        try { await db.unlinkTelegram(); showToast("Telegram disconnected."); await loadTelegram(); }
        catch (err) { showToast(err.message, "error"); }
      });
      return;
    }

    if (linkCode && new Date(linkCode.expires_at).getTime() > Date.now()) {
      const bot = linkCode.bot_username ? `@${escapeHtml(linkCode.bot_username)}` : "the bot";
      telegramPanel.innerHTML = `
        <div class="code-row">
          <span class="code" aria-label="Link code">${escapeHtml(linkCode.code)}</span>
          ${linkCode.deep_link ? `<a class="btn btn-primary" href="${escapeAttr(linkCode.deep_link)}" target="_blank" rel="noopener">Open Telegram</a>` : ""}
        </div>
        <ol class="steps">
          ${linkCode.deep_link ? `<li>Press <strong>Open Telegram</strong>, then <strong>Start</strong>. The code is sent for you.</li>` : ""}
          <li>${linkCode.deep_link ? "Or send" : "Send"} the code to ${bot} yourself.</li>
        </ol>
        <div class="row-actions">
          <span class="waiting"><span class="spin"></span>Waiting for your message. The code works for 15 minutes.</span>
          <button class="link-btn" id="tgCancel" type="button">Cancel</button>
        </div>`;
      $("tgCancel").addEventListener("click", () => { stopLinkPolling(); linkCode = null; renderTelegram(); });
      return;
    }

    linkCode = null;
    telegramPanel.innerHTML = `
      <ol class="steps">
        <li>Get a one-time code here.</li>
        <li>Send it to our bot on Telegram.</li>
        <li>That's it. Alerts arrive when a price drops.</li>
      </ol>
      <div><button class="btn btn-primary" id="tgConnect" type="button">Connect Telegram</button></div>`;
    $("tgConnect").addEventListener("click", async (e) => {
      e.target.disabled = true;
      try {
        linkCode = await db.createTelegramLink();
        renderTelegram();
        startLinkPolling();
      } catch (err) {
        e.target.disabled = false;
        showToast(err.message, "error");
      }
    });
  }

  function startLinkPolling() {
    stopLinkPolling();
    linkPoll = setInterval(async () => {
      if (!linkCode || new Date(linkCode.expires_at).getTime() < Date.now()) {
        stopLinkPolling();
        linkCode = null;
        renderTelegram();
        return;
      }
      const state = await db.getTelegram().catch(() => null);
      if (state && state.linked) {
        telegramState = state;
        linkCode = null;
        stopLinkPolling();
        renderTelegram();
        showToast("Telegram connected.");
      }
    }, 3000);
  }

  function stopLinkPolling() {
    clearInterval(linkPoll);
    linkPoll = null;
  }

  // ---------- Utilities ----------

  function symbolFor(currency = "INR") {
    return { INR: "₹", USD: "$", EUR: "€", GBP: "£" }[currency] || `${currency} `;
  }

  function money(amount, currency = "INR", digits) {
    if (amount === null || amount === undefined) return "N/A";
    const d = digits ?? (Number.isInteger(amount) ? 0 : 2);
    return symbolFor(currency) + Number(amount).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
  }

  function shortDate(value) {
    return new Date(value).toLocaleDateString(undefined, { day: "numeric", month: "short" });
  }

  function relative(ms) {
    const min = Math.max(1, Math.round(ms / 60_000));
    if (min < 60) return `${min} minute${min === 1 ? "" : "s"}`;
    const h = Math.round(min / 60);
    if (h < 48) return `${h} hour${h === 1 ? "" : "s"}`;
    const d = Math.round(h / 24);
    return `${d} days`;
  }

  function hours(n) {
    return n === 1 ? "hour" : `${Number(n.toFixed(1))} hours`;
  }

  function escapeHtml(str) {
    return String(str ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function escapeAttr(str) {
    return escapeHtml(str).replace(/'/g, "&#39;");
  }

  function showToast(message, type = "info") {
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    $("toastContainer").appendChild(toast);
    requestAnimationFrame(() => toast.classList.add("show"));
    setTimeout(() => {
      toast.classList.remove("show");
      setTimeout(() => toast.remove(), 250);
    }, 3600);
  }
});
