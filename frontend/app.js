(() => {
  const STATUS_OPTIONS = ["Available", "In Use", "Maintenance", "Faulty"];
  const TOKEN_KEY = "eyerov_auth_token";
  const USER_KEY = "eyerov_auth_user";

  // App state
  let authToken = localStorage.getItem(TOKEN_KEY) || "";
  let currentUser = null;
  let allItems = [];
  let activeFilter = "All";
  let searchQuery = "";
  let ws = null;
  let reconnectTimer = null;
  let pingTimer = null;
  let pendingDeleteId = null;

  try {
    const savedUser = localStorage.getItem(USER_KEY);
    if (savedUser) currentUser = JSON.parse(savedUser);
  } catch {
    currentUser = null;
  }

  // DOM references
  const loginView = document.getElementById("login-view");
  const appView = document.getElementById("app-view");
  const loginForm = document.getElementById("login-form");
  const loginUsername = document.getElementById("login-username");
  const loginPassword = document.getElementById("login-password");
  const loginError = document.getElementById("login-error");
  const fillDemoBtn = document.getElementById("fill-demo-btn");

  const wsStatusPill = document.getElementById("ws-status");
  const wsStatusText = document.getElementById("ws-status-text");
  const currentUserLabel = document.getElementById("current-user-label");
  const logoutBtn = document.getElementById("logout-btn");

  const countTotal = document.getElementById("count-total");
  const countAvailable = document.getElementById("count-available");
  const countInUse = document.getElementById("count-in-use");
  const countAttention = document.getElementById("count-attention");

  const searchInput = document.getElementById("search-input");
  const filterTabs = document.querySelectorAll(".filter-tab");
  const addBtn = document.getElementById("add-btn");
  const tbody = document.getElementById("equipment-tbody");
  const emptyState = document.getElementById("empty-state");

  // Add/Edit modal
  const itemModal = document.getElementById("item-modal");
  const itemModalTitle = document.getElementById("item-modal-title");
  const itemForm = document.getElementById("item-form");
  const itemIdInput = document.getElementById("item-id");
  const itemNameInput = document.getElementById("item-name");
  const itemTypeInput = document.getElementById("item-type");
  const itemStatusInput = document.getElementById("item-status");
  const itemFormError = document.getElementById("item-form-error");
  const modalCloseBtn = document.getElementById("modal-close-btn");
  const modalCancelBtn = document.getElementById("modal-cancel-btn");

  // Delete modal
  const deleteModal = document.getElementById("delete-modal");
  const deleteItemName = document.getElementById("delete-item-name");
  const deleteCloseBtn = document.getElementById("delete-close-btn");
  const deleteCancelBtn = document.getElementById("delete-cancel-btn");
  const deleteConfirmBtn = document.getElementById("delete-confirm-btn");

  const toastContainer = document.getElementById("toast-container");

  // --- Helpers ---
  function statusClass(status) {
    switch (status) {
      case "Available":
        return "status-available";
      case "In Use":
        return "status-in-use";
      case "Maintenance":
        return "status-maintenance";
      case "Faulty":
        return "status-faulty";
      default:
        return "";
    }
  }

  function formatTimestamp(isoString) {
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return isoString;
    return date.toLocaleString([], {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  }

  function showToast(message, isError = false) {
    const toast = document.createElement("div");
    toast.className = isError ? "toast toast-error" : "toast";
    toast.textContent = message;
    toastContainer.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 3600);
  }

  async function apiFetch(url, options = {}) {
    const headers = {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    };
    if (authToken) {
      headers.Authorization = `Bearer ${authToken}`;
    }

    const res = await fetch(url, { ...options, headers });
    if (res.status === 401 && url !== "/api/login") {
      handleLogout("Session expired. Please sign in again.");
      throw new Error("Unauthorized");
    }

    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || "Request failed. Please try again.");
    }
    return data;
  }

  // --- Auth & View Switching ---
  function showLoginView() {
    closeWebSocket();
    loginView.classList.remove("hidden");
    appView.classList.add("hidden");
    loginPassword.value = "";
  }

  function showAppView() {
    loginView.classList.add("hidden");
    appView.classList.remove("hidden");
    currentUserLabel.textContent = currentUser
      ? `${currentUser.username} (${currentUser.role})`
      : "";
  }

  function handleLogout(toastMessage) {
    authToken = "";
    currentUser = null;
    allItems = [];
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    showLoginView();
    if (toastMessage) {
      loginError.textContent = toastMessage;
      loginError.classList.remove("hidden");
    }
  }

  // --- WebSocket Live Updates ---
  function setWsBadge(connected) {
    if (connected) {
      wsStatusPill.classList.remove("ws-offline");
      wsStatusPill.classList.add("ws-live");
      wsStatusText.textContent = "Live";
    } else {
      wsStatusPill.classList.remove("ws-live");
      wsStatusPill.classList.add("ws-offline");
      wsStatusText.textContent = "Reconnecting...";
    }
  }

  function closeWebSocket() {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (pingTimer) {
      clearInterval(pingTimer);
      pingTimer = null;
    }
    if (ws) {
      ws.onclose = null;
      ws.close();
      ws = null;
    }
  }

  function connectWebSocket() {
    closeWebSocket();
    if (!authToken) return;

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws/equipment?token=${encodeURIComponent(authToken)}`;

    ws = new WebSocket(wsUrl);

    ws.onopen = () => {
      setWsBadge(true);
      pingTimer = setInterval(() => {
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send("ping");
        }
      }, 25000);
    };

    ws.onmessage = (event) => {
      if (event.data === "pong") return;
      try {
        const msg = JSON.parse(event.data);
        handleRealtimeEvent(msg);
      } catch {
        // Ignore non-JSON messages
      }
    };

    ws.onclose = (event) => {
      setWsBadge(false);
      if (pingTimer) {
        clearInterval(pingTimer);
        pingTimer = null;
      }
      if (event.code === 4401) {
        handleLogout("Session expired. Please sign in again.");
        return;
      }
      if (authToken) {
        reconnectTimer = setTimeout(connectWebSocket, 2000);
      }
    };

    ws.onerror = () => {
      setWsBadge(false);
    };
  }

  function handleRealtimeEvent(msg) {
    const { event, item, by, previous_status: prevStatus } = msg;
    if (!item) return;

    if (event === "created") {
      if (!allItems.some((row) => row.id === item.id)) {
        allItems.unshift(item);
      }
      render(item.id);
      showToast(`Live: "${item.name}" added (${item.status}) by ${by}`);
    } else if (event === "status_changed") {
      upsertItem(item);
      render(item.id);
      showToast(`Live: "${item.name}" ${prevStatus} → ${item.status} (${by})`);
    } else if (event === "updated") {
      upsertItem(item);
      render(item.id);
      showToast(`Live: "${item.name}" updated by ${by}`);
    } else if (event === "deleted") {
      allItems = allItems.filter((row) => row.id !== item.id);
      render();
      showToast(`Live: "${item.name}" deleted by ${by}`);
    }
  }

  function upsertItem(updated) {
    const idx = allItems.findIndex((row) => row.id === updated.id);
    if (idx >= 0) {
      allItems[idx] = updated;
    } else {
      allItems.unshift(updated);
    }
  }

  // --- Data Loading & Rendering ---
  async function loadEquipment() {
    const items = await apiFetch("/api/equipment");
    allItems = items;
    render();
  }

  function renderSummary() {
    const available = allItems.filter((i) => i.status === "Available").length;
    const inUse = allItems.filter((i) => i.status === "In Use").length;
    const attention = allItems.filter(
      (i) => i.status === "Maintenance" || i.status === "Faulty"
    ).length;

    countTotal.textContent = String(allItems.length);
    countAvailable.textContent = String(available);
    countInUse.textContent = String(inUse);
    countAttention.textContent = String(attention);
  }

  function getFilteredItems() {
    const query = searchQuery.trim().toLowerCase();
    return allItems.filter((item) => {
      const matchesStatus = activeFilter === "All" || item.status === activeFilter;
      const matchesQuery =
        !query ||
        item.name.toLowerCase().includes(query) ||
        item.type.toLowerCase().includes(query);
      return matchesStatus && matchesQuery;
    });
  }

  function render(highlightId = null) {
    renderSummary();
    const visible = getFilteredItems();

    tbody.innerHTML = "";
    if (visible.length === 0) {
      emptyState.classList.remove("hidden");
      return;
    }
    emptyState.classList.add("hidden");

    for (const item of visible) {
      const tr = document.createElement("tr");
      if (highlightId !== null && item.id === highlightId) {
        tr.classList.add("live-updated");
      }

      // Name cell
      const nameTd = document.createElement("td");
      const nameSpan = document.createElement("span");
      nameSpan.className = "item-name";
      nameSpan.textContent = item.name;
      const idSpan = document.createElement("span");
      idSpan.className = "item-id";
      idSpan.textContent = `#${item.id}`;
      nameTd.append(nameSpan, idSpan);

      // Type cell
      const typeTd = document.createElement("td");
      const typeBadge = document.createElement("span");
      typeBadge.className = "type-badge";
      typeBadge.textContent = item.type;
      typeTd.appendChild(typeBadge);

      // Inline live status dropdown cell
      const statusTd = document.createElement("td");
      const select = document.createElement("select");
      select.className = `status-select ${statusClass(item.status)}`;
      select.setAttribute("aria-label", `Status for ${item.name}`);
      for (const optionValue of STATUS_OPTIONS) {
        const option = document.createElement("option");
        option.value = optionValue;
        option.textContent = optionValue;
        if (optionValue === item.status) option.selected = true;
        select.appendChild(option);
      }
      select.addEventListener("change", async () => {
        const newStatus = select.value;
        select.className = `status-select ${statusClass(newStatus)}`;
        try {
          const updated = await apiFetch(`/api/equipment/${item.id}/status`, {
            method: "PATCH",
            body: JSON.stringify({ status: newStatus }),
          });
          upsertItem(updated);
          render(updated.id);
        } catch (err) {
          showToast(err.message || "Could not update status.", true);
          render();
        }
      });
      statusTd.appendChild(select);

      // Timestamp cell
      const timeTd = document.createElement("td");
      timeTd.className = "timestamp";
      timeTd.textContent = formatTimestamp(item.updated_at);

      // Actions cell
      const actionsTd = document.createElement("td");
      actionsTd.className = "col-actions";
      const group = document.createElement("div");
      group.className = "action-group";

      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "btn btn-outline btn-sm";
      editBtn.textContent = "Edit";
      editBtn.addEventListener("click", () => openEditModal(item));

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn btn-danger-outline btn-sm";
      delBtn.textContent = "Delete";
      delBtn.addEventListener("click", () => openDeleteModal(item));

      group.append(editBtn, delBtn);
      actionsTd.appendChild(group);

      tr.append(nameTd, typeTd, statusTd, timeTd, actionsTd);
      tbody.appendChild(tr);
    }
  }

  // --- Modals ---
  function openAddModal() {
    itemIdInput.value = "";
    itemModalTitle.textContent = "Add Equipment";
    itemNameInput.value = "";
    itemTypeInput.value = "ROV Unit";
    itemStatusInput.value = "Available";
    itemFormError.classList.add("hidden");
    itemModal.classList.remove("hidden");
    setTimeout(() => itemNameInput.focus(), 20);
  }

  function openEditModal(item) {
    itemIdInput.value = String(item.id);
    itemModalTitle.textContent = "Edit Equipment";
    itemNameInput.value = item.name;

    // Preserve custom types if any were created via the API
    const hasOption = Array.from(itemTypeInput.options).some((opt) => opt.value === item.type);
    if (!hasOption) {
      const custom = document.createElement("option");
      custom.value = item.type;
      custom.textContent = item.type;
      itemTypeInput.appendChild(custom);
    }

    itemTypeInput.value = item.type;
    itemStatusInput.value = item.status;
    itemFormError.classList.add("hidden");
    itemModal.classList.remove("hidden");
    setTimeout(() => itemNameInput.focus(), 20);
  }

  function closeItemModal() {
    itemModal.classList.add("hidden");
  }

  function openDeleteModal(item) {
    pendingDeleteId = item.id;
    deleteItemName.textContent = item.name;
    deleteModal.classList.remove("hidden");
  }

  function closeDeleteModal() {
    pendingDeleteId = null;
    deleteModal.classList.add("hidden");
  }

  // --- Event Listeners ---
  fillDemoBtn.addEventListener("click", () => {
    loginUsername.value = "operator";
    loginPassword.value = "eyerov123";
    loginError.classList.add("hidden");
  });

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    loginError.classList.add("hidden");
    try {
      const data = await apiFetch("/api/login", {
        method: "POST",
        body: JSON.stringify({
          username: loginUsername.value.trim(),
          password: loginPassword.value,
        }),
      });
      authToken = data.token;
      currentUser = data.user;
      localStorage.setItem(TOKEN_KEY, authToken);
      localStorage.setItem(USER_KEY, JSON.stringify(currentUser));
      showAppView();
      await loadEquipment();
      connectWebSocket();
    } catch (err) {
      loginError.textContent = err.message || "Invalid username or password.";
      loginError.classList.remove("hidden");
    }
  });

  logoutBtn.addEventListener("click", () => handleLogout());

  searchInput.addEventListener("input", () => {
    searchQuery = searchInput.value;
    render();
  });

  filterTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      filterTabs.forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      activeFilter = tab.dataset.status || "All";
      render();
    });
  });

  addBtn.addEventListener("click", openAddModal);
  modalCloseBtn.addEventListener("click", closeItemModal);
  modalCancelBtn.addEventListener("click", closeItemModal);

  itemModal.addEventListener("click", (event) => {
    if (event.target === itemModal) closeItemModal();
  });

  itemForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    itemFormError.classList.add("hidden");

    const id = itemIdInput.value;
    const payload = {
      name: itemNameInput.value.trim(),
      type: itemTypeInput.value,
      status: itemStatusInput.value,
    };

    if (!payload.name) {
      itemFormError.textContent = "Equipment name is required.";
      itemFormError.classList.remove("hidden");
      return;
    }

    try {
      if (id) {
        const updated = await apiFetch(`/api/equipment/${id}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        upsertItem(updated);
        render(updated.id);
      } else {
        const created = await apiFetch("/api/equipment", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        if (!allItems.some((row) => row.id === created.id)) {
          allItems.unshift(created);
        }
        render(created.id);
      }
      closeItemModal();
    } catch (err) {
      itemFormError.textContent = err.message || "Could not save item.";
      itemFormError.classList.remove("hidden");
    }
  });

  deleteCloseBtn.addEventListener("click", closeDeleteModal);
  deleteCancelBtn.addEventListener("click", closeDeleteModal);
  deleteModal.addEventListener("click", (event) => {
    if (event.target === deleteModal) closeDeleteModal();
  });

  deleteConfirmBtn.addEventListener("click", async () => {
    if (pendingDeleteId === null) return;
    const targetId = pendingDeleteId;
    try {
      await apiFetch(`/api/equipment/${targetId}`, { method: "DELETE" });
      allItems = allItems.filter((row) => row.id !== targetId);
      render();
      closeDeleteModal();
    } catch (err) {
      showToast(err.message || "Could not delete item.", true);
      closeDeleteModal();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (!itemModal.classList.contains("hidden")) closeItemModal();
      if (!deleteModal.classList.contains("hidden")) closeDeleteModal();
    }
  });

  // --- Boot ---
  async function init() {
    if (!authToken) {
      showLoginView();
      return;
    }
    try {
      const me = await apiFetch("/api/me");
      currentUser = me;
      localStorage.setItem(USER_KEY, JSON.stringify(currentUser));
      showAppView();
      await loadEquipment();
      connectWebSocket();
    } catch {
      showLoginView();
    }
  }

  init();
})();
