const form = document.getElementById("search-form");
const dateInput = document.getElementById("date");
const prefectureSelect = document.getElementById("prefecture");
const statusEl = document.getElementById("status");
const resultsEl = document.getElementById("results");

function todayISO() {
  const d = new Date();
  const tzOffset = d.getTimezoneOffset() * 60000;
  return new Date(d - tzOffset).toISOString().slice(0, 10);
}

async function loadPrefectures() {
  try {
    const res = await fetch("/api/prefectures");
    const data = await res.json();
    for (const pref of data.prefectures) {
      const opt = document.createElement("option");
      opt.value = pref;
      opt.textContent = pref;
      prefectureSelect.appendChild(opt);
    }
  } catch (e) {
    // 一覧取得に失敗しても「すべて」検索は可能なので致命的ではない
    console.error("prefectures load failed", e);
  }
}

function scoreClass(score) {
  if (score >= 75) return "score-good";
  if (score >= 50) return "score-mid";
  return "score-low";
}

function weatherPill(r) {
  const parts = [];
  if (r.weather_temp !== null && r.weather_temp !== undefined) {
    parts.push(`🌡️ ${r.weather_temp}℃`);
  }
  if (r.weather_precip_mm !== null && r.weather_precip_mm !== undefined) {
    parts.push(`☔ ${r.weather_precip_mm}mm`);
  }
  if (r.weather_wind_kmh !== null && r.weather_wind_kmh !== undefined) {
    parts.push(`💨 ${r.weather_wind_kmh}km/h`);
  }
  const sourceLabel = {
    forecast: "天気予報",
    archive: "過去実測",
    climatology: "平年値目安",
  }[r.weather_source] || r.weather_source;
  parts.push(`(${sourceLabel})`);
  return parts.join(" ");
}

function renderCard(r, index) {
  const card = document.createElement("article");
  card.className = "card" + (index === 0 ? " rank-1" : "");

  const cautions = [...(r.dynamic_cautions || []), ...(r.static_cautions || [])];

  card.innerHTML = `
    <div class="card-head">
      <div class="card-title">
        <span class="rank">#${index + 1}</span>
        <h2>${r.name}</h2>
        <span class="place">${r.prefecture} ${r.area}</span>
      </div>
      <div class="score-badge ${scoreClass(r.score)}">おすすめ度 ${r.score}</div>
    </div>

    <div class="window-box">
      <div class="time">⏰ ${r.recommended_window}</div>
      <div class="meta">
        <span>干潮 ${r.low_tide_time}頃 (${r.low_tide_cm}cm)</span>
        <span>潮回り: ${r.tide_phase || "―"}</span>
        ${r.night_alt_time ? `<span>夜間にも干潮あり (${r.night_alt_time}頃・夜行性種向け)</span>` : ""}
      </div>
    </div>

    <div class="weather-row">
      <span class="pill">${weatherPill(r)}</span>
      <span class="pill">${r.species_note}</span>
    </div>

    <div class="species-row">
      ${r.target_species.map((s) => `<span class="species-chip">${s}</span>`).join("")}
    </div>

    <p class="notes">${r.notes}</p>

    ${cautions.length ? `
    <div class="cautions">
      <strong>⚠ 注意事項</strong>
      <ul>${cautions.map((c) => `<li>${c}</li>`).join("")}</ul>
    </div>` : ""}

    <div class="card-footer">
      <span class="difficulty-tag">難易度: ${r.difficulty} / 地形: ${r.substrate}</span>
      <a class="map-link" href="${r.map_url}" target="_blank" rel="noopener">地図で見る →</a>
    </div>
  `;
  return card;
}

async function search(event) {
  event.preventDefault();
  resultsEl.innerHTML = "";
  statusEl.hidden = false;
  statusEl.textContent = "検索中…";

  const date = dateInput.value;
  const prefecture = prefectureSelect.value;
  const params = new URLSearchParams({ date });
  if (prefecture) params.set("prefecture", prefecture);

  try {
    const res = await fetch(`/api/recommend?${params.toString()}`);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `HTTPエラー: ${res.status}`);
    }
    const data = await res.json();
    statusEl.hidden = true;
    if (data.results.length === 0) {
      statusEl.hidden = false;
      statusEl.textContent = "該当するスポットが見つかりませんでした。";
      return;
    }
    data.results.forEach((r, i) => resultsEl.appendChild(renderCard(r, i)));
  } catch (e) {
    statusEl.hidden = false;
    statusEl.textContent = `エラー: ${e.message}`;
  }
}

dateInput.value = todayISO();
form.addEventListener("submit", search);
loadPrefectures().then(() => search(new Event("submit")));
