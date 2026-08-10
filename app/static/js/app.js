function formatMoney(amount) {
    return Number(amount || 0).toLocaleString('ar-IQ') + ' د.ع';
}

function showToast(message, type = 'info') {
    const alert = $(`<div class="alert alert-${type} alert-dismissible fade show position-fixed" style="top:20px;left:20px;z-index:9999">${message}<button type="button" class="btn-close" data-bs-dismiss="alert"></button></div>`);
    $('body').append(alert);
    setTimeout(() => alert.alert('close'), 4000);
}

function ensureInvoiceModal() {
    if ($('#invoiceDetailModal').length) return;
    $('body').append(`
<div class="modal fade" id="invoiceDetailModal" tabindex="-1" aria-hidden="true">
  <div class="modal-dialog modal-lg modal-dialog-scrollable">
    <div class="modal-content">
      <div class="modal-header">
        <h5 class="modal-title"><i class="fas fa-receipt"></i> تفاصيل الفاتورة</h5>
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="إغلاق"></button>
      </div>
      <div class="modal-body" id="invoiceDetailBody">
        <div class="text-center text-muted py-4">جاري التحميل...</div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">إغلاق</button>
      </div>
    </div>
  </div>
</div>`);
}

function viewInvoice(ref) {
    if (!ref) {
        showToast('لا يوجد رقم فاتورة', 'warning');
        return;
    }
    ensureInvoiceModal();
    const modalEl = document.getElementById('invoiceDetailModal');
    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    $('#invoiceDetailBody').html('<div class="text-center text-muted py-4"><i class="fas fa-spinner fa-spin"></i> جاري التحميل...</div>');
    modal.show();

    $.get('/api/invoice/' + encodeURIComponent(ref))
        .done(function (res) {
            if (!res.success) {
                $('#invoiceDetailBody').html('<div class="alert alert-danger">' + (res.error || 'خطأ') + '</div>');
                return;
            }
            const inv = res.invoice || {};
            const items = res.items || [];
            const customer = res.customer;
            const account = res.account;
            const payments = res.payments || [];
            const payLabel = inv.payment_type === 'installment' ? 'دين'
                : inv.payment_type === 'split' ? 'مقسّم' : 'نقد';

            let html = `
<div class="row g-2 mb-3">
  <div class="col-md-4"><div class="text-muted small">رقم الفاتورة</div><strong>${inv.invoice_number || ref}</strong></div>
  <div class="col-md-4"><div class="text-muted small">التاريخ</div><strong>${(inv.created_at || '').toString().slice(0, 16)}</strong></div>
  <div class="col-md-4"><div class="text-muted small">الدفع</div><strong>${payLabel}</strong></div>
  <div class="col-md-4"><div class="text-muted small">الزبون</div><strong>${customer ? customer.name : 'زبون نقدي'}</strong></div>
  <div class="col-md-4"><div class="text-muted small">الإجمالي</div><strong>${formatMoney(inv.total_amount)}</strong></div>
  <div class="col-md-4"><div class="text-muted small">الخصم</div><strong>${formatMoney(inv.discount)}</strong></div>
</div>`;

            if (account) {
                html += `
<div class="alert alert-light border mb-3">
  <div class="row text-center">
    <div class="col-4"><div class="text-muted small">مبلغ الدين</div><strong>${formatMoney(account.total_amount)}</strong></div>
    <div class="col-4"><div class="text-muted small">مدفوع</div><strong class="text-success">${formatMoney(account.paid_amount)}</strong></div>
    <div class="col-4"><div class="text-muted small">متبقي</div><strong class="text-danger">${formatMoney(account.remaining)}</strong></div>
  </div>
  <div class="text-center mt-1 small">الحالة: <span class="badge bg-${account.status === 'closed' ? 'success' : 'warning'}">${account.status === 'closed' ? 'مسدد' : 'قائم'}</span></div>
</div>`;
            }

            html += `<h6 class="mb-2">المواد</h6>
<div class="table-responsive mb-3">
<table class="table table-sm table-bordered mb-0">
<thead><tr><th>المادة</th><th>الكمية</th><th>السعر</th><th>المجموع</th></tr></thead><tbody>`;
            if (!items.length) {
                html += '<tr><td colspan="4" class="text-center text-muted">لا توجد مواد</td></tr>';
            } else {
                items.forEach(function (it) {
                    const line = Number(it.quantity || 0) * Number(it.price || 0);
                    html += `<tr>
                      <td>${it.name || ''}</td>
                      <td>${it.quantity}</td>
                      <td>${formatMoney(it.price)}</td>
                      <td>${formatMoney(line)}</td>
                    </tr>`;
                });
            }
            html += '</tbody></table></div>';

            if (payments.length) {
                html += `<h6 class="mb-2">سجل دفعات هذه الفاتورة</h6>
<div class="table-responsive">
<table class="table table-sm mb-0">
<thead><tr><th>التاريخ</th><th>المبلغ</th><th>الكاشير</th><th>ملاحظات</th></tr></thead><tbody>`;
                payments.forEach(function (p) {
                    html += `<tr>
                      <td>${(p.created_at || '').toString().slice(0, 16)}</td>
                      <td>${formatMoney(p.amount)}</td>
                      <td>${p.cashier || ''}</td>
                      <td>${p.notes || ''}</td>
                    </tr>`;
                });
                html += '</tbody></table></div>';
            }

            $('#invoiceDetailBody').html(html);
        })
        .fail(function () {
            $('#invoiceDetailBody').html('<div class="alert alert-danger">تعذّر تحميل الفاتورة</div>');
        });
}

$(document).ready(function() {
    $('#page-back-btn').on('click', function() {
        if (window.history.length > 1) {
            window.history.back();
        } else {
            window.location.href = '/';
        }
    });

    $('form[data-confirm]').on('submit', function(e) {
        if (!confirm($(this).data('confirm'))) e.preventDefault();
    });

    $(document).on('click', '[data-view-invoice]', function (e) {
        e.preventDefault();
        viewInvoice($(this).data('view-invoice'));
    });

    // Read cached update status (no network call - never slows down page loads)
    if ($('#update-badge').length) {
        $.get('/api/update/status', function(res) {
            if (res.success && res.update && res.update.available) {
                $('#update-badge').show();
            }
        }).fail(function() {});
    }
});
