/**
 * main.js - Client-side interactions for ShipStation V1 UI
 * Theme switching, safety confirmation modals, cURL copying, JSON tools, and table sorting.
 */

// 1. Theme Management (Dark / Light)
(function initTheme() {
  const savedTheme = localStorage.getItem('theme') || 'light';
  document.documentElement.setAttribute('data-bs-theme', savedTheme);

  document.addEventListener('DOMContentLoaded', () => {
    const toggleBtn = document.getElementById('themeToggleBtn');
    const themeIcon = document.getElementById('themeIcon');
    if (!toggleBtn || !themeIcon) return;

    function updateIcon(theme) {
      if (theme === 'dark') {
        themeIcon.className = 'bi bi-sun-fill text-warning';
      } else {
        themeIcon.className = 'bi bi-moon-stars';
      }
    }
    updateIcon(savedTheme);

    toggleBtn.addEventListener('click', () => {
      const current = document.documentElement.getAttribute('data-bs-theme') || 'light';
      const nextTheme = current === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-bs-theme', nextTheme);
      localStorage.setItem('theme', nextTheme);
      updateIcon(nextTheme);
    });
  });
})();

// 2. Sidebar Live Search Filter
document.addEventListener('DOMContentLoaded', () => {
  const searchInput = document.getElementById('endpointSearchInput');
  if (!searchInput) return;

  searchInput.addEventListener('input', (e) => {
    const query = e.target.value.toLowerCase().trim();
    const links = document.querySelectorAll('.endpoint-sidebar-link');
    const groupItems = document.querySelectorAll('.sidebar-group-item');

    links.forEach(link => {
      const name = link.dataset.endpointName || '';
      const path = link.dataset.endpointPath || '';
      const method = link.dataset.endpointMethod || '';
      const matches = !query || name.includes(query) || path.includes(query) || method.includes(query);
      link.style.display = matches ? 'flex' : 'none';
    });

    groupItems.forEach(group => {
      const visibleLinks = group.querySelectorAll('.endpoint-sidebar-link[style*="display: flex"]');
      const allLinks = group.querySelectorAll('.endpoint-sidebar-link');
      const collapseEl = group.querySelector('.accordion-collapse');
      
      if (query) {
        if (visibleLinks.length > 0) {
          group.style.display = 'block';
          if (collapseEl && !collapseEl.classList.contains('show')) {
            const bsCollapse = bootstrap.Collapse.getOrCreateInstance(collapseEl, { toggle: false });
            bsCollapse.show();
          }
        } else {
          group.style.display = 'none';
        }
      } else {
        group.style.display = 'block';
      }
    });
  });
});

// 3. Endpoint Page Controller
function initEndpointPage(config) {
  const form = document.getElementById('endpointForm');
  const copyCurlBtn = document.getElementById('copyCurlBtn');
  const copyJsonBtn = document.getElementById('copyJsonBtn');
  const formatJsonBtn = document.getElementById('formatJsonBtn');
  const resetJsonBtn = document.getElementById('resetJsonBtn');
  const jsonTextarea = document.getElementById('json_body');
  const webhookSelect = document.getElementById('webhookEventSelect');
  const triggerConfirmBtn = document.getElementById('triggerConfirmBtn');
  const safetyModalEl = document.getElementById('safetyConfirmModal');

  // Copy as cURL
  if (copyCurlBtn) {
    copyCurlBtn.addEventListener('click', () => {
      const curlText = copyCurlBtn.dataset.curl || '';
      if (!curlText) return;
      navigator.clipboard.writeText(curlText).then(() => {
        const originalHtml = copyCurlBtn.innerHTML;
        copyCurlBtn.innerHTML = '<i class="bi bi-check2 text-success"></i> <span class="text-success">Copied!</span>';
        setTimeout(() => { copyCurlBtn.innerHTML = originalHtml; }, 2000);
      }).catch(err => {
        alert('Could not copy cURL: ' + err);
      });
    });
  }

  // Copy raw JSON
  if (copyJsonBtn) {
    copyJsonBtn.addEventListener('click', () => {
      const codeBlock = document.querySelector('#rawJsonBlock code');
      if (!codeBlock) return;
      navigator.clipboard.writeText(codeBlock.innerText).then(() => {
        const originalHtml = copyJsonBtn.innerHTML;
        copyJsonBtn.innerHTML = '<i class="bi bi-check2 text-success"></i> Copied!';
        setTimeout(() => { copyJsonBtn.innerHTML = originalHtml; }, 2000);
      });
    });
  }

  // Format JSON in textarea
  if (formatJsonBtn && jsonTextarea) {
    formatJsonBtn.addEventListener('click', () => {
      try {
        const parsed = JSON.parse(jsonTextarea.value);
        jsonTextarea.value = JSON.stringify(parsed, null, 2);
      } catch (e) {
        alert('JSON syntax error: ' + e.message);
      }
    });
  }

  // Reset JSON to default sample
  if (resetJsonBtn && jsonTextarea) {
    resetJsonBtn.addEventListener('click', () => {
      const defaultSample = jsonTextarea.dataset.defaultSample;
      if (defaultSample) {
        jsonTextarea.value = defaultSample;
      }
    });
  }

  // Webhook event dropdown auto-sync
  if (webhookSelect && jsonTextarea) {
    webhookSelect.addEventListener('change', () => {
      try {
        const payload = JSON.parse(jsonTextarea.value || '{}');
        payload.event = webhookSelect.value;
        jsonTextarea.value = JSON.stringify(payload, null, 2);
      } catch (e) {
        // Fallback simple regex replace if JSON is currently invalid
        jsonTextarea.value = jsonTextarea.value.replace(/"event"\s*:\s*"[^"]*"/, `"event": "${webhookSelect.value}"`);
      }
    });
  }

  // Safety Confirmation Modal for Write Operations
  if (config.isWrite && triggerConfirmBtn && safetyModalEl && form) {
    const modal = new bootstrap.Modal(safetyModalEl);
    const modalMethodBadge = document.getElementById('modalMethodBadge');
    const modalTargetUrl = document.getElementById('modalTargetUrl');
    const modalBodyPreview = document.getElementById('modalBodyPreview');
    const modalBodyContainer = document.getElementById('modalBodyContainer');
    const modalConfirmSendBtn = document.getElementById('modalConfirmSendBtn');

    triggerConfirmBtn.addEventListener('click', () => {
      // Validate HTML5 required fields
      if (!form.checkValidity()) {
        form.reportValidity();
        return;
      }

      // Compute target URL with path params
      let cleanPath = config.path;
      const pathInputs = form.querySelectorAll('input[name^="path_"]');
      pathInputs.forEach(input => {
        const paramName = input.name.replace('path_', '');
        const val = encodeURIComponent(input.value.trim());
        cleanPath = cleanPath.replace(`{${paramName}}`, val);
      });

      // Gather query params
      const queryInputs = form.querySelectorAll('input[name^="query_"], select[name^="query_"]');
      const qParams = new URLSearchParams();
      queryInputs.forEach(input => {
        const val = input.value.trim();
        if (val) {
          const qName = input.name.replace('query_', '');
          qParams.append(qName, val);
        }
      });

      const qString = qParams.toString();
      const displayUrl = qString ? `${cleanPath}?${qString}` : cleanPath;

      modalMethodBadge.textContent = config.method;
      modalMethodBadge.className = `input-group-text fw-bold text-white badge-${config.method.toLowerCase()}`;
      modalTargetUrl.value = displayUrl;

      // Body preview
      if (jsonTextarea && jsonTextarea.value.trim()) {
        modalBodyContainer.style.display = 'block';
        try {
          modalBodyPreview.textContent = JSON.stringify(JSON.parse(jsonTextarea.value), null, 2);
        } catch (e) {
          modalBodyPreview.textContent = jsonTextarea.value;
        }
      } else {
        modalBodyContainer.style.display = 'none';
      }

      modal.show();
    });

    modalConfirmSendBtn.addEventListener('click', () => {
      modalConfirmSendBtn.disabled = true;
      modalConfirmSendBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span> Executing...';
      form.submit();
    });
  }

  // Setup Client-side Table Filter & Sort
  initTableFeatures();
}

// 4. Interactive Table Features (Filter & Sort)
function initTableFeatures() {
  const filterInput = document.getElementById('tableFilterInput');
  const table = document.getElementById('responseDataTable');
  if (!table) return;

  // Filter rows
  if (filterInput) {
    filterInput.addEventListener('input', (e) => {
      const q = e.target.value.toLowerCase().trim();
      const rows = table.querySelectorAll('tbody tr');
      rows.forEach(r => {
        const text = r.textContent.toLowerCase();
        r.style.display = !q || text.includes(q) ? '' : 'none';
      });
    });
  }

  // Sort columns
  const headers = table.querySelectorAll('th.sortable-th');
  let currentSort = { col: -1, asc: true };

  headers.forEach(th => {
    th.addEventListener('click', () => {
      const colIdx = parseInt(th.dataset.column, 10);
      const isAsc = currentSort.col === colIdx ? !currentSort.asc : true;
      currentSort = { col: colIdx, asc: isAsc };

      const tbody = table.querySelector('tbody');
      const rows = Array.from(tbody.querySelectorAll('tr'));

      rows.sort((rowA, rowB) => {
        const cellA = (rowA.children[colIdx]?.textContent || '').trim();
        const cellB = (rowB.children[colIdx]?.textContent || '').trim();
        const numA = parseFloat(cellA);
        const numB = parseFloat(cellB);

        if (!isNaN(numA) && !isNaN(numB)) {
          return isAsc ? numA - numB : numB - numA;
        }
        return isAsc ? cellA.localeCompare(cellB) : cellB.localeCompare(cellA);
      });

      rows.forEach(r => tbody.appendChild(r));

      // Update header icons
      headers.forEach(h => {
        const icon = h.querySelector('i');
        if (icon) icon.className = 'bi bi-arrow-down-up text-muted small';
      });
      const activeIcon = th.querySelector('i');
      if (activeIcon) {
        activeIcon.className = isAsc ? 'bi bi-sort-down text-primary small' : 'bi bi-sort-up text-primary small';
      }
    });
  });
}
