// SmartFlow - Arabic Warehouse Management System

document.addEventListener('DOMContentLoaded', function () {

  // Sidebar toggle
  const toggleBtn = document.getElementById('sidebarToggle');
  const sidebar = document.getElementById('sidebar');
  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener('click', function () {
      sidebar.classList.toggle('collapsed');
    });
  }

  // Auto-dismiss alerts after 5 seconds
  document.querySelectorAll('.alert-dismissible').forEach(function (alert) {
    setTimeout(function () {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      if (bsAlert) bsAlert.close();
    }, 5000);
  });

  // Confirm delete actions
  document.querySelectorAll('[data-confirm]').forEach(function (el) {
    el.addEventListener('click', function (e) {
      if (!confirm(this.dataset.confirm || 'هل أنت متأكد؟')) {
        e.preventDefault();
      }
    });
  });

  // Number formatter for Arabic
  document.querySelectorAll('.num-ar').forEach(function (el) {
    const val = parseFloat(el.textContent);
    if (!isNaN(val)) {
      el.textContent = val.toLocaleString('ar-SA');
    }
  });

  // Auto-calculate rejected = received - accepted in GRN form
  document.querySelectorAll('input[name="received_qty"]').forEach(function (recInput, i) {
    const row = recInput.closest('tr');
    if (!row) return;
    const accInput = row.querySelector('input[name="accepted_qty"]');
    const rejInput = row.querySelector('input[name="rejected_qty"]');
    if (!accInput || !rejInput) return;

    function calcRejected() {
      const rec = parseFloat(recInput.value) || 0;
      const acc = parseFloat(accInput.value) || 0;
      rejInput.value = Math.max(0, rec - acc).toFixed(2);
    }

    recInput.addEventListener('input', function () {
      accInput.value = recInput.value;
      calcRejected();
    });
    accInput.addEventListener('input', calcRejected);
  });

  // Today's date for date inputs without value
  const today = new Date().toISOString().split('T')[0];
  document.querySelectorAll('input[type="date"]').forEach(function (el) {
    if (!el.value && !el.required) {
      // Leave empty
    }
  });

  // Highlight overdue rows
  document.querySelectorAll('[data-need-date]').forEach(function (el) {
    const d = new Date(el.dataset.needDate);
    if (d < new Date()) {
      el.closest('tr')?.classList.add('table-danger');
    }
  });

});
