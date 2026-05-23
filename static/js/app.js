const API_BASE = "/api";
const compareIds = new Set();
let currentPage = 1;

function getToken() {
  return localStorage.getItem("token") || "";
}

function getUserId() {
  return localStorage.getItem("user_id") || "";
}

function isLoggedIn() {
  return Boolean(getToken() && getUserId());
}

function showToast(message) {
  const toastEl = document.querySelector("#feedbackToast");
  const bodyEl = document.querySelector("#feedbackToastBody");
  if (!toastEl || !bodyEl || !window.bootstrap) {
    alert(message);
    return;
  }
  bodyEl.textContent = message;
  window.bootstrap.Toast.getOrCreateInstance(toastEl).show();
}

function redirectToLoginWithPrompt(message = "请先登录") {
  showToast(message);
  window.setTimeout(() => {
    location.href = "/login";
  }, 800);
}

function guardProtectedEntry(anchor, message) {
  if (!anchor) return;
  anchor.addEventListener("click", (event) => {
    if (isLoggedIn()) return;
    event.preventDefault();
    redirectToLoginWithPrompt(message);
  });
}

function updateAuthEntry(username = "") {
  const authEntry = document.querySelector("#authEntry");
  const logoutEntry = document.querySelector("#logoutEntry");
  const loggedIn = isLoggedIn();

  if (authEntry) {
    authEntry.textContent = loggedIn ? (username ? `欢迎您，${username}` : "个人中心") : "登录 / 注册";
    authEntry.href = loggedIn ? "/profile" : "/login";
  }

  if (logoutEntry) {
    logoutEntry.classList.toggle("d-none", !loggedIn);
  }
}

function logout() {
  localStorage.removeItem("token");
  localStorage.removeItem("user_id");
  updateAuthEntry();
  showToast("已退出登录");
  window.setTimeout(() => {
    location.href = "/";
  }, 500);
}

function bindLogoutActions() {
  const homeLogout = document.querySelector("#logoutEntry");
  if (homeLogout) {
    homeLogout.addEventListener("click", logout);
  }

  document.querySelectorAll(".js-logout").forEach((button) => {
    button.addEventListener("click", logout);
  });
}

function imageSrc(item) {
  return item.image_proxy_url || "https://via.placeholder.com/640x360?text=Car";
}

async function apiFetch(path, options = {}) {
  const headers = options.headers || {};
  if (getToken()) headers.Authorization = `Bearer ${getToken()}`;
  if (!headers["Content-Type"] && options.body) headers["Content-Type"] = "application/json";
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  return response.json();
}

async function loadCars(page = 1) {
  const list = document.querySelector("#carList");
  if (!list) return;
  currentPage = page;
  const params = new URLSearchParams({ page, limit: 9 });
  [["brand", "#brandFilter"], ["fuel_type", "#fuelFilter"], ["price_min", "#priceMin"], ["price_max", "#priceMax"], ["keyword", "#keyword"]]
    .forEach(([name, selector]) => {
      const value = document.querySelector(selector)?.value;
      if (value) params.set(name, value);
    });
  const result = await apiFetch(`/cars?${params.toString()}`);
  document.querySelector("#carTotal").textContent = result.total || 0;
  list.innerHTML = (result.items || []).map(renderCarCard).join("");
  bindCarCardActions(list);
  renderPagination(result.page || 1, result.pages || 1);
}

function renderPagination(page, pages) {
  const root = document.querySelector("#pagination");
  if (!root) return;
  if (pages <= 1) {
    root.innerHTML = "";
    return;
  }
  const items = [];
  const start = Math.max(1, page - 2);
  const end = Math.min(pages, page + 2);
  items.push(`<li class="page-item ${page === 1 ? "disabled" : ""}"><button class="page-link" data-page="${page - 1}">上一页</button></li>`);
  for (let i = start; i <= end; i += 1) {
    items.push(`<li class="page-item ${i === page ? "active" : ""}"><button class="page-link" data-page="${i}">${i}</button></li>`);
  }
  items.push(`<li class="page-item ${page === pages ? "disabled" : ""}"><button class="page-link" data-page="${page + 1}">下一页</button></li>`);
  root.innerHTML = items.join("");
  root.querySelectorAll("button[data-page]").forEach((button) => {
    button.addEventListener("click", () => {
      const next = Number(button.dataset.page);
      if (next >= 1 && next <= pages) loadCars(next);
    });
  });
}

async function loadCarOptions() {
  const result = await apiFetch("/cars/meta/options");
  const data = result.data || {};
  const brandInput = document.querySelector("#brandFilter");
  if (brandInput && data.brands) {
    brandInput.setAttribute("list", "brandOptions");
    if (!document.querySelector("#brandOptions")) {
      const datalist = document.createElement("datalist");
      datalist.id = "brandOptions";
      datalist.innerHTML = data.brands.map((brand) => `<option value="${brand}"></option>`).join("");
      document.body.appendChild(datalist);
    }
  }
}

function renderCarCard(item) {
  return `
    <div class="col-md-6 col-xl-4">
      <div class="car-card h-100">
        <img class="car-image" src="${imageSrc(item)}" alt="${item.model}" loading="lazy">
        <div class="p-3">
          <div class="d-flex justify-content-between gap-2">
            <div>
              <div class="fw-semibold">${item.model}</div>
              <div class="text-secondary small">${item.brand} / ${item.series || "-"}</div>
            </div>
            <div class="text-end">
              <div class="fw-bold text-danger">${item.price_guide ?? "-"} 万</div>
              <div class="metric">${item.fuel_type || "未知动力"}</div>
            </div>
          </div>
          <div class="mt-3 d-flex flex-wrap gap-2">
            <span class="metric">轴距 ${item.wheelbase || "-"} mm</span>
            <span class="metric">续航 ${item.electric_range || 0} km</span>
            <span class="metric">${item.gearbox || "-"}</span>
          </div>
          <div class="mt-3 d-flex gap-2">
            <a class="btn btn-sm btn-outline-secondary" href="${item.detail_url}">查看</a>
            <button class="btn btn-sm btn-outline-dark js-compare" data-id="${item.id}">对比</button>
            <button class="btn btn-sm btn-accent js-favorite" data-id="${item.id}">收藏</button>
          </div>
        </div>
      </div>
    </div>
  `;
}

function bindCarCardActions(container) {
  container.querySelectorAll(".js-favorite").forEach((button) => button.addEventListener("click", async () => {
    if (!isLoggedIn()) {
      showToast("请先登录后再收藏");
      setTimeout(() => { location.href = "/login"; }, 600);
      return;
    }
    await trackBehavior(button.dataset.id, "favorite");
    showToast("已加入收藏");
  }));

  container.querySelectorAll(".js-compare").forEach((button) => button.addEventListener("click", async () => {
    compareIds.add(Number(button.dataset.id));
    const countEl = document.querySelector("#compareCount");
    if (countEl) countEl.textContent = compareIds.size;
    if (isLoggedIn()) await trackBehavior(button.dataset.id, "compare");
    showToast("已加入对比");
  }));
}

async function submitCompare() {
  if (!compareIds.size) {
    showToast("请先选择要对比的车型");
    return;
  }
  const result = await apiFetch("/cars/compare", {
    method: "POST",
    body: JSON.stringify({ car_ids: [...compareIds] }),
  });
  const panel = document.querySelector("#compareResult");
  if (panel) panel.textContent = JSON.stringify(result.data, null, 2);
  showToast(`已生成 ${compareIds.size} 台车的对比结果`);
}

async function trackBehavior(carId, behaviorType) {
  if (!isLoggedIn()) return;
  await apiFetch("/behavior", {
    method: "POST",
    body: JSON.stringify({ car_id: Number(carId), behavior_type: behaviorType }),
  });
}

async function loadRecommend() {
  const list = document.querySelector("#recommendList");
  if (!list) return;
  const suffix = isLoggedIn() ? `?user_id=${getUserId()}&n=6` : "?n=6";
  list.innerHTML = '<div class="metric">推荐加载中，请稍候...</div>';
  const result = await apiFetch(`/recommend${suffix}`);
  const list2 = document.querySelector("#recommendList");
  if (!list2) return;
  const rows = result.recommendations || [];
  list2.innerHTML = rows.length
    ? rows.map((item) => `
      <div class="col-md-6">
        <div class="car-card h-100">
          <img class="car-image" src="${imageSrc(item.car_info)}" alt="${item.car_info.model}" loading="lazy">
          <div class="p-3">
            <div class="d-flex justify-content-between">
              <div class="fw-semibold">${item.car_info.model}</div>
              <div class="fw-bold text-danger">${item.car_info.price_guide ?? "-"} 万</div>
            </div>
            <div class="mt-2 reason-chip">${item.reason}</div>
            <div class="mt-2 metric">推荐分数 ${item.score}</div>
            <div class="mt-3 d-flex gap-2">
              <a class="btn btn-sm btn-outline-secondary" href="/car/${item.car_id}">查看详情</a>
              <button class="btn btn-sm btn-outline-dark" onclick="addRecommendCompare(${item.car_id})">加入对比</button>
            </div>
          </div>
        </div>
      </div>
    `).join("")
    : '<div class="metric">暂无推荐结果</div>';
}

function addRecommendCompare(carId) {
  compareIds.add(Number(carId));
  const countEl = document.querySelector("#compareCount");
  if (countEl) countEl.textContent = compareIds.size;
  showToast("推荐车型已加入对比");
}

async function loadProfile() {
  const profileForm = document.querySelector("#profileForm");
  const summary = document.querySelector("#behaviorSummary");
  const authEntry = document.querySelector("#authEntry");
  if (!profileForm && !summary && !authEntry) return;
  if (!isLoggedIn()) return;
  const result = await apiFetch("/user/profile");
  const data = result.data;
  if (!data) return;
  const mapping = {
    "#profileEmail": data.email || "",
    "#profileAge": data.age || "",
    "#profileGender": data.gender || "",
    "#profileBudgetMin": data.budget_min || "",
    "#profileBudgetMax": data.budget_max || "",
    "#profileFuel": data.preferred_fuel || "",
  };
  Object.entries(mapping).forEach(([selector, value]) => {
    const el = document.querySelector(selector);
    if (el) el.value = value;
  });
  if (summary) {
    const items = Object.entries(data.behavior_summary || {});
    summary.textContent = items.length ? items.map(([k, v]) => `${k}: ${v}`).join(" / ") : "暂无行为数据";
  }
  updateAuthEntry(data.username);
}

async function saveProfile(event) {
  event.preventDefault();
  const payload = {
    email: document.querySelector("#profileEmail").value,
    age: Number(document.querySelector("#profileAge").value || 0) || null,
    gender: document.querySelector("#profileGender").value || null,
    budget_min: Number(document.querySelector("#profileBudgetMin").value || 0) || null,
    budget_max: Number(document.querySelector("#profileBudgetMax").value || 0) || null,
    preferred_fuel: document.querySelector("#profileFuel").value || null,
  };
  const result = await apiFetch("/user/profile", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
  if (result.code === 200) {
    showToast("画像已更新");
    loadProfile();
    loadRecommend();
  } else {
    showToast(result.message || "更新失败");
  }
}

async function loadBehaviorHistory() {
  await loadBehaviorSection({
    rootSelector: "#historyList",
    paginationSelector: "#historyPagination",
    behaviorType: "",
    page: 1,
    limit: 8,
    emptyText: "暂无历史行为",
  });
}

function renderBehaviorItems(items, emptyText) {
  return items.length
    ? items.map((item) => `
      <div class="history-item">
        <div class="fw-semibold">${item.car_info?.model || "未知车型"}</div>
        <div class="metric">${item.behavior_type} · 权重 ${item.weight} · ${new Date(item.timestamp).toLocaleString()}</div>
      </div>
    `).join("")
    : `<div class="metric">${emptyText}</div>`;
}

function renderSimplePagination(rootSelector, page, pages, onChange) {
  const root = document.querySelector(rootSelector);
  if (!root) return;
  if (pages <= 1) {
    root.innerHTML = "";
    return;
  }

  const items = [];
  items.push(`<li class="page-item ${page === 1 ? "disabled" : ""}"><button class="page-link" data-page="${page - 1}">上一页</button></li>`);
  for (let i = 1; i <= pages; i += 1) {
    items.push(`<li class="page-item ${i === page ? "active" : ""}"><button class="page-link" data-page="${i}">${i}</button></li>`);
  }
  items.push(`<li class="page-item ${page === pages ? "disabled" : ""}"><button class="page-link" data-page="${page + 1}">下一页</button></li>`);
  root.innerHTML = items.join("");

  root.querySelectorAll("button[data-page]").forEach((button) => {
    button.addEventListener("click", () => {
      const next = Number(button.dataset.page);
      if (next >= 1 && next <= pages) onChange(next);
    });
  });
}

async function loadBehaviorSection({ rootSelector, paginationSelector, behaviorType, page = 1, limit = 8, emptyText }) {
  const list = document.querySelector(rootSelector);
  if (!list || !getUserId()) return;

  const params = new URLSearchParams({
    user_id: getUserId(),
    page,
    limit,
  });
  if (behaviorType) params.set("behavior_type", behaviorType);

  const result = await apiFetch(`/behavior?${params.toString()}`);
  const data = result.data || {};
  const items = data.items || [];
  list.innerHTML = renderBehaviorItems(items, emptyText);
  renderSimplePagination(paginationSelector, data.page || 1, data.pages || 1, (nextPage) => {
    loadBehaviorSection({ rootSelector, paginationSelector, behaviorType, page: nextPage, limit, emptyText });
  });
}

async function loadMyActionPages() {
  if (!document.querySelector("#favoriteList") && !document.querySelector("#compareHistoryList")) return;
  await Promise.all([
    loadBehaviorSection({
      rootSelector: "#favoriteList",
      paginationSelector: "#favoritePagination",
      behaviorType: "favorite",
      page: 1,
      limit: 6,
      emptyText: "暂无收藏记录",
    }),
    loadBehaviorSection({
      rootSelector: "#compareHistoryList",
      paginationSelector: "#comparePagination",
      behaviorType: "compare",
      page: 1,
      limit: 6,
      emptyText: "暂无对比记录",
    }),
  ]);
}

async function login(event) {
  event.preventDefault();
  const result = await apiFetch("/user/login", {
    method: "POST",
    body: JSON.stringify({
      username: document.querySelector("#username").value,
      password: document.querySelector("#password").value,
    }),
  });
  if (result.token) {
    localStorage.setItem("token", result.token);
    localStorage.setItem("user_id", result.user_id);
    location.href = "/";
  } else {
    showToast(result.message || "登录失败");
  }
}

async function register(event) {
  event.preventDefault();
  const result = await apiFetch("/user/register", {
    method: "POST",
    body: JSON.stringify({
      username: document.querySelector("#regUsername").value,
      password: document.querySelector("#regPassword").value,
      email: document.querySelector("#regEmail").value,
      budget_min: Number(document.querySelector("#regBudgetMin").value || 0) || null,
      budget_max: Number(document.querySelector("#regBudgetMax").value || 0) || null,
      preferred_fuel: document.querySelector("#regFuel").value,
    }),
  });
  if (result.code === 200) {
    showToast("注册成功，请登录");
  } else {
    showToast(result.message || "注册失败");
  }
}

async function loadCarDetailPage() {
  const body = document.body;
  const carId = body?.dataset?.carId;
  if (!carId) return;
  const result = await apiFetch(`/cars/${carId}`);
  const car = result.data;
  if (!car) return;

  document.querySelector("#detailTitle").textContent = car.model;
  const image = document.querySelector("#detailImage");
  image.src = car.image_proxy_url || "https://via.placeholder.com/640x360?text=Car";
  image.alt = car.model;

  const meta = [
    ["品牌", car.brand],
    ["车系", car.series],
    ["指导价", `${car.price_guide ?? "-"} 万`],
    ["动力类型", car.fuel_type || "-"],
    ["变速箱", car.gearbox || "-"],
    ["轴距", car.wheelbase ? `${car.wheelbase} mm` : "-"],
    ["续航", `${car.electric_range || 0} km`],
    ["最大功率", car.max_power ? `${car.max_power} kW` : "-"],
  ];
  document.querySelector("#detailMeta").innerHTML = meta.map(([k, v]) => `
    <div class="col-6">
      <div class="spec-item">
        <div class="small text-secondary">${k}</div>
        <div class="fw-semibold">${v}</div>
      </div>
    </div>
  `).join("");

  const specs = Object.entries(car.feature_json?.raw_specs || {});
  document.querySelector("#detailSpecs").innerHTML = specs.length
    ? specs.map(([k, v]) => `
      <div class="col-md-6 col-xl-4">
        <div class="spec-item">
          <div class="small text-secondary">${k}</div>
          <div class="fw-semibold">${v || "-"}</div>
        </div>
      </div>
    `).join("")
    : '<div class="metric">暂无更多参数</div>';

  if (isLoggedIn()) {
    trackBehavior(carId, "view");
  }
  document.querySelector("#detailFavorite")?.addEventListener("click", async () => {
    if (!isLoggedIn()) {
      showToast("请先登录后再收藏");
      setTimeout(() => { location.href = "/login"; }, 600);
      return;
    }
    await trackBehavior(carId, "favorite");
    showToast("已收藏该车型");
  });
  document.querySelector("#detailCompare")?.addEventListener("click", async () => {
    compareIds.add(Number(carId));
    if (isLoggedIn()) await trackBehavior(carId, "compare");
    showToast("已加入对比");
  });
}

document.addEventListener("DOMContentLoaded", () => {
  const requiresAuth = document.body?.dataset?.requiresAuth === "true";
  if (requiresAuth && !isLoggedIn()) {
    redirectToLoginWithPrompt("请先登录后再访问该页面");
    return;
  }

  updateAuthEntry();
  guardProtectedEntry(document.querySelector("#profileEntry"), "请先登录后再进入个人中心");
  guardProtectedEntry(document.querySelector("#recommendEntry"), "请先登录后再查看推荐页");
  bindLogoutActions();

  document.querySelector("#filterForm")?.addEventListener("submit", (event) => {
    event.preventDefault();
    loadCars(1);
  });
  document.querySelector("#compareSubmit")?.addEventListener("click", submitCompare);
  document.querySelector("#loginForm")?.addEventListener("submit", login);
  document.querySelector("#registerForm")?.addEventListener("submit", register);
  document.querySelector("#profileForm")?.addEventListener("submit", saveProfile);
  if (document.querySelector("#filterForm")) {
    loadCarOptions();
    loadCars();
  }
  if (document.querySelector("#recommendList")) {
    loadRecommend();
  }
  if (document.querySelector("#profileForm") || document.querySelector("#authEntry")) {
    loadProfile();
  }
  if (document.querySelector("#historyList")) {
    loadBehaviorHistory();
  }
  loadMyActionPages();
  loadCarDetailPage();
});
