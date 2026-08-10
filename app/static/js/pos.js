let cart = [];
let lastInvoice = null;
let searchTimeout = null;
let saleMode = 'retail'; // retail | wholesale

function updateTotal() {
    const discount = parseFloat($('#discount').val()) || 0;
    const surcharge = parseFloat($('#surcharge').val()) || 0;
    let total = cart.reduce((s, i) => s + i.quantity * i.price, 0) - discount + surcharge;
    if (!isFinite(total) || total < 0) total = 0;
    $('#total-display').text(formatMoney(total));
    return total;
}

function isWeightProduct(productOrFlag) {
    const v = (productOrFlag && typeof productOrFlag === 'object')
        ? productOrFlag.is_weight
        : productOrFlag;
    return v === true || v === 1 || v === '1';
}

function normalizeQty(qty, isWeight) {
    const n = Number(qty);
    if (!isFinite(n) || n <= 0) return isWeight ? 0.5 : 1;
    if (isWeight) return Math.round(n * 1000) / 1000;
    return Math.max(1, Math.round(n));
}

function stockUnitsOf(item) {
    if (item.stock_units != null && isFinite(Number(item.stock_units))) {
        return Number(item.stock_units);
    }
    const pack = Math.max(1, Number(item.pack_qty) || 1);
    return Number(item.quantity) * (item.sale_mode === 'wholesale' ? pack : 1);
}

function cartStockUsed(productId, exceptIdx) {
    let used = 0;
    cart.forEach((item, idx) => {
        if (exceptIdx != null && idx === exceptIdx) return;
        if (item.product_id === productId) used += stockUnitsOf(item);
    });
    return used;
}

function setSaleMode(mode) {
    saleMode = mode === 'wholesale' ? 'wholesale' : 'retail';
    const $retail = $('#btn-mode-retail');
    const $wholesale = $('#btn-mode-wholesale');
    $retail.toggleClass('active-retail', saleMode === 'retail')
        .toggleClass('btn-outline-success', saleMode !== 'retail')
        .toggleClass('btn-success', false);
    $wholesale.toggleClass('active-wholesale', saleMode === 'wholesale')
        .toggleClass('btn-outline-primary', saleMode !== 'wholesale');
    if (saleMode === 'retail') {
        $retail.addClass('active-retail').removeClass('btn-outline-success');
        $wholesale.removeClass('active-wholesale').addClass('btn-outline-primary');
    } else {
        $wholesale.addClass('active-wholesale').removeClass('btn-outline-primary');
        $retail.removeClass('active-retail').addClass('btn-outline-success');
    }
}

function renderCart() {
    const tbody = $('#cart-body');
    tbody.empty();
    cart.forEach((item, idx) => {
        const weight = isWeightProduct(item);
        const qty = normalizeQty(item.quantity, weight);
        item.quantity = qty;
        item.stock_units = stockUnitsOf({ ...item, quantity: qty });
        const modeTag = item.sale_mode === 'wholesale' ? ' <small class="text-primary">(جملة)</small>' : '';
        const row = $(`
            <tr>
                <td>${item.name}${modeTag}</td>
                <td><input type="number" class="form-control form-control-sm qty-input" data-idx="${idx}" value="${qty}" min="${weight ? '0.001' : '1'}" step="${weight ? '0.001' : '1'}" style="width:70px"></td>
                <td>${formatMoney(item.price)}</td>
                <td>${formatMoney(qty * item.price)}</td>
                <td><button class="btn btn-sm btn-outline-danger remove-item" data-idx="${idx}"><i class="fas fa-times"></i></button></td>
            </tr>
        `);
        tbody.append(row);
    });
    updateTotal();
}

function addToCart(product) {
    const weight = isWeightProduct(product);
    const stock = parseFloat(product.stock) || 0;
    const wholesalePrice = parseFloat(product.wholesale_price) || 0;
    const packQty = Math.max(1, parseInt(product.pack_qty, 10) || 1);
    const mode = saleMode;

    if (mode === 'wholesale') {
        if (weight) {
            showToast('البيع بالوزن لا يدعم وضع الجملة', 'warning');
            return;
        }
        if (wholesalePrice <= 0 || packQty < 2) {
            showToast('هذا المنتج غير مضبوط للجملة — أدخل سعر الجملة وعدد القطع في السيت من المنتجات', 'warning');
            return;
        }
    }

    const price = mode === 'wholesale' ? wholesalePrice : parseFloat(product.price);
    if (!isFinite(price) || price < 0) {
        showToast('سعر المنتج غير صالح - يرجى تعديله من شاشة المنتجات', 'danger');
        return;
    }

    const addUnits = mode === 'wholesale' ? packQty : (weight ? 0.5 : 1);
    const used = cartStockUsed(product.id);
    if (used + addUnits > stock + 1e-9) {
        showToast('الكمية غير كافية في المخزون', 'danger');
        return;
    }
    if (stock <= 0) {
        showToast('المنتج نفد من المخزون', 'danger');
        return;
    }

    const existing = cart.find(i => i.product_id === product.id && i.sale_mode === mode);
    if (existing) {
        const nextQty = normalizeQty(existing.quantity + (weight ? 0.5 : 1), weight);
        const nextUnits = mode === 'wholesale' ? nextQty * packQty : nextQty;
        if (cartStockUsed(product.id) - stockUnitsOf(existing) + nextUnits > stock + 1e-9) {
            showToast('الكمية غير كافية في المخزون', 'danger');
            return;
        }
        existing.quantity = nextQty;
        existing.stock_units = nextUnits;
        existing.pack_qty = packQty;
        existing.is_weight = weight ? 1 : 0;
    } else {
        const qty = normalizeQty(weight ? 0.5 : 1, weight);
        cart.push({
            product_id: product.id,
            name: mode === 'wholesale' ? `${product.name} (سيت)` : product.name,
            price: price,
            quantity: qty,
            is_weight: weight ? 1 : 0,
            stock: stock,
            sale_mode: mode,
            pack_qty: mode === 'wholesale' ? packQty : 1,
            stock_units: mode === 'wholesale' ? packQty : qty,
            retail_price: parseFloat(product.price) || 0,
            wholesale_price: wholesalePrice,
        });
    }
    renderCart();
    $('#barcode-input').val('').focus();
}

function scanBarcode(code) {
    if (!code.trim()) return;
    $.ajax({
        url: '/api/product/scan',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({ barcode: code.trim() }),
        success: function(res) {
            if (res.success) addToCart(res.product);
        },
        error: function(xhr) {
            const err = xhr.responseJSON?.error || 'خطأ';
            showToast(err, 'danger');
            $('#barcode-input').val('').focus();
        }
    });
}

function completeSale(paymentType, options) {
    const doPrint = !!(options && options.print);
    if (cart.length === 0) {
        showToast('السلة فارغة', 'warning');
        return;
    }
    const total = updateTotal();
    const customerId = $('#customer-id').val() || null;
    const customerName = $('#customer-search').val().trim();

    const payload = {
        items: cart.map(i => ({
            product_id: i.product_id,
            name: i.name,
            quantity: i.quantity,
            price: i.price,
            stock_units: stockUnitsOf(i),
            sale_mode: i.sale_mode || 'retail',
            pack_qty: i.pack_qty || 1,
        })),
        payment_type: paymentType,
        customer_id: customerId,
        customer_name: customerName,
        cash_amount: paymentType === 'cash' ? total : 0,
        installment_amount: paymentType === 'installment' ? total : 0,
        discount: parseFloat($('#discount').val()) || 0,
        surcharge: parseFloat($('#surcharge').val()) || 0,
    };

    $.ajax({
        url: '/api/sale/complete',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify(payload),
        success: function(res) {
            showToast(paymentType === 'installment' ? 'تم تسجيل البيع بالدين بنجاح' : 'تمت العملية بنجاح', 'success');
            lastInvoice = res;
            cart = [];
            renderCart();
            $('#discount').val(0);
            $('#surcharge').val(0);
            $('#customer-id').val('');
            $('#customer-search').val('');
            $('#selected-customer').text('');
            if (doPrint) printReceipt(res);
            updateCustomerDisplay(total, 'تم الدفع');
        },
        error: function(xhr) {
            showToast(xhr.responseJSON?.error || 'فشلت العملية', 'danger');
        }
    });
}

function handleDebtClick(doPrint) {
    if (cart.length === 0) {
        showToast('السلة فارغة', 'warning');
        return;
    }
    const opts = { print: !!doPrint };
    const customerId = $('#customer-id').val();
    if (customerId) {
        completeSale('installment', opts);
        return;
    }

    const typedName = $('#customer-search').val().trim();
    if (!typedName) {
        showToast('اكتب اسم الزبون لتسجيل الدين عليه', 'warning');
        $('#customer-search').focus();
        return;
    }

    $.ajax({
        url: '/api/customers/find-or-create',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({ name: typedName }),
        success: function(res) {
            $('#customer-id').val(res.customer.id);
            const badge = res.created ? ' (زبون جديد ✓)' : '';
            $('#selected-customer').html(`<strong>${res.customer.name}</strong>${badge}`);
            completeSale('installment', opts);
        },
        error: function(xhr) {
            showToast(xhr.responseJSON?.error || 'تعذّر تسجيل الزبون', 'danger');
        }
    });
}

function buildReceiptHtml(invoice) {
    const cfg = window.POS_CONFIG || {};
    const storeName = cfg.storeName || '';
    const header = cfg.receiptHeader || '';
    const phone = cfg.storePhone || '';
    const footer = cfg.receiptFooter || '';
    const widthMm = parseInt(cfg.receiptWidthMm, 10) === 58 ? 58 : 80;
    const isDebt = invoice.payment_type === 'installment';

    let itemsHtml = '';
    (invoice.items || []).forEach(i => {
        const lineTotal = Number(i.price) * Number(i.quantity);
        itemsHtml += `
            <tr>
                <td class="r-name">${i.name}</td>
                <td class="r-qty">${i.quantity}</td>
                <td class="r-price">${Number(i.price).toLocaleString()}</td>
                <td class="r-total">${lineTotal.toLocaleString()}</td>
            </tr>`;
    });

    const discount = Number(invoice.discount || 0);
    const surcharge = Number(invoice.surcharge || 0);
    const cashierLine = (cfg.receiptShowCashier && cfg.cashierName)
        ? `<div class="r-row"><span>الكاشير</span><span>${cfg.cashierName}</span></div>` : '';
    const customerLine = (isDebt && invoice.customer_name)
        ? `<div class="r-row"><span>الزبون</span><span>${invoice.customer_name}</span></div>` : '';
    const discountLine = discount > 0
        ? `<div class="r-row"><span>الخصم</span><span>-${discount.toLocaleString()}</span></div>` : '';
    const surchargeLine = surcharge > 0
        ? `<div class="r-row"><span>إضافة</span><span>+${surcharge.toLocaleString()}</span></div>` : '';

    return `
    <html dir="rtl" lang="ar">
    <head>
    <meta charset="utf-8">
    <style>
        @page { size: ${widthMm}mm auto; margin: 0; }
        * { box-sizing: border-box; }
        body { margin: 0; padding: 2mm 3mm; font-family: 'Tahoma', 'Arial', sans-serif; font-size: ${widthMm === 58 ? '10px' : '12px'}; color: #000; width: ${widthMm}mm; }
        .r-center { text-align: center; }
        .r-store { font-size: ${widthMm === 58 ? '13px' : '16px'}; font-weight: bold; }
        .r-sub { font-size: ${widthMm === 58 ? '9px' : '11px'}; color: #333; }
        .r-line { border-top: 1px dashed #000; margin: 3px 0; }
        .r-row { display: flex; justify-content: space-between; padding: 1px 0; }
        table { width: 100%; border-collapse: collapse; margin: 3px 0; }
        th, td { padding: 2px 1px; text-align: right; vertical-align: top; }
        th { border-bottom: 1px solid #000; font-size: ${widthMm === 58 ? '9px' : '11px'}; }
        .r-qty, .r-price, .r-total { text-align: center; white-space: nowrap; }
        .r-name { word-break: break-word; }
        .r-total-box { font-size: ${widthMm === 58 ? '13px' : '15px'}; font-weight: bold; text-align: center; margin: 4px 0; }
        .r-footer { text-align: center; font-size: ${widthMm === 58 ? '9px' : '11px'}; margin-top: 4px; }
        .r-badge { text-align: center; font-weight: bold; margin: 2px 0; }
    </style>
    </head>
    <body>
        <div class="r-center r-store">${storeName}</div>
        ${header ? `<div class="r-center r-sub">${header}</div>` : ''}
        ${phone ? `<div class="r-center r-sub">${phone}</div>` : ''}
        <div class="r-line"></div>
        <div class="r-row"><span>الفاتورة</span><span>${invoice.invoice_number || ''}</span></div>
        <div class="r-row"><span>التاريخ</span><span>${new Date().toLocaleString('ar-IQ')}</span></div>
        ${cashierLine}
        ${customerLine}
        <div class="r-line"></div>
        <table>
            <thead><tr><th class="r-name">المادة</th><th>كمية</th><th>سعر</th><th>مجموع</th></tr></thead>
            <tbody>${itemsHtml}</tbody>
        </table>
        <div class="r-line"></div>
        ${discountLine}
        ${surchargeLine}
        <div class="r-total-box">الإجمالي: ${Number(invoice.total).toLocaleString()} د.ع</div>
        <div class="r-badge">${isDebt ? 'دين' : 'نقد'}</div>
        ${footer ? `<div class="r-footer">${footer}</div>` : ''}
    </body>
    </html>`;
}

function markInvoicePrinted(invoice, onOk) {
    if (!invoice || !invoice.invoice_id) {
        if (onOk) onOk();
        return;
    }
    $.ajax({
        url: '/api/invoice/' + invoice.invoice_id + '/mark-printed',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({}),
        success: function(res) {
            invoice.printed_at = res.printed_at;
            if (onOk) onOk();
        },
        error: function(xhr) {
            const body = xhr.responseJSON || {};
            if (body.already_printed) {
                invoice.printed_at = body.printed_at;
                showToast(body.error || 'هذه الفاتورة طُبعت مسبقاً', 'warning');
                return;
            }
            if (onOk) onOk();
        }
    });
}

function printReceipt(invoice, {forceCheck = true} = {}) {
    if (!invoice) return;
    if (forceCheck && invoice.printed_at) {
        showToast('هذه الفاتورة طُبعت مسبقاً — لن تُطبع مرة ثانية', 'warning');
        return;
    }

    const doPrint = function() {
        let iframe = document.getElementById('print-frame');
        if (!iframe) {
            iframe = document.createElement('iframe');
            iframe.id = 'print-frame';
            iframe.style.position = 'fixed';
            iframe.style.right = '-9999px';
            iframe.style.bottom = '-9999px';
            iframe.style.width = '0';
            iframe.style.height = '0';
            iframe.style.border = '0';
            document.body.appendChild(iframe);
        }

        const doc = iframe.contentWindow.document;
        doc.open();
        doc.write(buildReceiptHtml(invoice));
        doc.close();

        setTimeout(function() {
            try {
                iframe.contentWindow.focus();
                iframe.contentWindow.print();
            } catch (e) {
                showToast('تعذّرت الطباعة: ' + e.message, 'danger');
            }
        }, 250);
    };

    if (forceCheck) {
        markInvoicePrinted(invoice, doPrint);
    } else {
        doPrint();
    }
}

function updateCustomerDisplay(total, status) {
    try {
        localStorage.setItem('pos_display', JSON.stringify({ total, status, time: Date.now() }));
    } catch(e) {}
}

$(document).ready(function() {
    let barcodeBurstTimer = null;
    setSaleMode('retail');

    $('#btn-mode-retail').on('click', function() { setSaleMode('retail'); $('#barcode-input').focus(); });
    $('#btn-mode-wholesale').on('click', function() { setSaleMode('wholesale'); $('#barcode-input').focus(); });

    $('#barcode-input').on('keydown', function(e) {
        if (e.key === 'Enter') {
            e.preventDefault();
            clearTimeout(barcodeBurstTimer);
            clearTimeout(searchTimeout);
            scanBarcode($(this).val());
        }
    });

    $('#barcode-input').on('input', function() {
        const q = $(this).val().trim();
        clearTimeout(barcodeBurstTimer);
        clearTimeout(searchTimeout);
        if (!q) { $('#search-results').removeClass('show'); return; }

        barcodeBurstTimer = setTimeout(function() {
            const isCode = /^[0-9A-Za-z\-]+$/.test(q);
            if (isCode) {
                $('#search-results').removeClass('show');
                scanBarcode(q);
                return;
            }
            if (q.length < 2) { $('#search-results').removeClass('show'); return; }
            $.get('/api/products/search', { q }, function(res) {
                const box = $('#search-results').empty();
                (res.products || []).forEach(p => {
                    box.append(`<div class="search-item" data-id="${p.id}" data-name="${p.name}" data-price="${p.price}" data-stock="${p.stock}" data-wholesale-price="${p.wholesale_price || 0}" data-pack-qty="${p.pack_qty || 1}" data-is-weight="${p.is_weight || 0}">${p.name} - ${formatMoney(p.price)}</div>`);
                });
                box.addClass('show');
            });
        }, 120);
    });

    $(document).on('click', '.search-item', function() {
        addToCart({
            id: parseInt($(this).data('id')),
            name: $(this).data('name'),
            price: $(this).data('price'),
            stock: $(this).data('stock'),
            wholesale_price: $(this).data('wholesale-price'),
            pack_qty: $(this).data('pack-qty'),
            is_weight: $(this).data('is-weight') || 0,
        });
        $('#search-results').removeClass('show');
    });

    $('.quick-key-btn').on('click', function() {
        addToCart({
            id: parseInt($(this).data('product-id')),
            name: $(this).data('name'),
            price: $(this).data('price'),
            stock: $(this).data('stock'),
            wholesale_price: $(this).data('wholesale-price'),
            pack_qty: $(this).data('pack-qty'),
            is_weight: 0,
        });
    });

    $(document).on('click', '.remove-item', function() {
        cart.splice($(this).data('idx'), 1);
        renderCart();
    });

    $(document).on('change', '.qty-input', function() {
        const idx = $(this).data('idx');
        const item = cart[idx];
        if (!item) return;
        const nextQty = normalizeQty($(this).val(), isWeightProduct(item));
        const pack = Math.max(1, Number(item.pack_qty) || 1);
        const nextUnits = item.sale_mode === 'wholesale' ? nextQty * pack : nextQty;
        const usedOthers = cartStockUsed(item.product_id, idx);
        if (usedOthers + nextUnits > (parseFloat(item.stock) || 0) + 1e-9) {
            showToast('الكمية غير كافية في المخزون', 'danger');
            renderCart();
            return;
        }
        item.quantity = nextQty;
        item.stock_units = nextUnits;
        renderCart();
    });

    $('#discount, #surcharge').on('input', updateTotal);

    $('#btn-cash').on('click', () => completeSale('cash', { print: false }));
    $('#btn-cash-print').on('click', () => completeSale('cash', { print: true }));
    $('#btn-debt').on('click', () => handleDebtClick(false));
    $('#btn-debt-print').on('click', () => handleDebtClick(true));

    $('#btn-hold').on('click', function() {
        if (cart.length === 0) {
            showToast('السلة فارغة', 'warning');
            return;
        }
        const customerId = $('#customer-id').val() || null;
        $.ajax({
            url: '/api/sale/hold',
            method: 'POST',
            contentType: 'application/json',
            data: JSON.stringify({
                items: cart,
                customer_id: customerId ? parseInt(customerId, 10) : null,
            }),
            success: function() {
                cart = [];
                renderCart();
                $('#discount').val(0);
                $('#surcharge').val(0);
                showToast('تم تعليق الفاتورة', 'info');
                location.reload();
            },
            error: function(xhr) {
                showToast(xhr.responseJSON?.error || 'فشل تعليق الفاتورة', 'danger');
            }
        });
    });

    $('.btn-restore-held').on('click', function() {
        const id = $(this).data('id');
        $.get('/api/sale/held/' + id)
            .done(function(res) {
                if (!res.success || !Array.isArray(res.cart)) {
                    showToast('تعذّر استرجاع الفاتورة', 'danger');
                    return;
                }
                cart = res.cart.map(i => ({
                    product_id: i.product_id,
                    name: i.name,
                    price: Number(i.price),
                    quantity: Number(i.quantity),
                    is_weight: i.is_weight || 0,
                    stock: Number(i.stock) || 999999,
                    sale_mode: i.sale_mode || 'retail',
                    pack_qty: i.pack_qty || 1,
                    stock_units: i.stock_units != null ? Number(i.stock_units) : null,
                }));
                cart.forEach(i => { i.stock_units = stockUnitsOf(i); });
                if (res.customer_id) $('#customer-id').val(res.customer_id);
                renderCart();
                showToast('تم استرجاع الفاتورة', 'info');
            })
            .fail(function(xhr) {
                showToast(xhr.responseJSON?.error || 'تعذّر استرجاع الفاتورة', 'danger');
            });
    });

    $('#btn-clear').on('click', function() {
        if (confirm('مسح السلة؟')) { cart = []; renderCart(); }
    });

    $('#customer-search').on('input', function() {
        const q = $(this).val();
        $('#customer-id').val('');
        clearTimeout(searchTimeout);
        if (q.length < 1) { $('#customer-results').removeClass('show'); return; }
        searchTimeout = setTimeout(function() {
            $.get('/api/customers/search', { q }, function(res) {
                const box = $('#customer-results').empty();
                res.customers.forEach(c => {
                    box.append(`<div class="search-item customer-item" data-id="${c.id}" data-name="${c.name}" data-phone="${c.phone || ''}" data-remaining="${c.remaining}">
                        ${c.name} ${c.phone ? '('+c.phone+')' : ''} - متبقي: ${formatMoney(c.remaining)}
                    </div>`);
                });
                box.addClass('show');
            });
        }, 300);
    });

    $(document).on('click', '.customer-item', function() {
        $('#customer-id').val($(this).data('id'));
        $('#selected-customer').html(`<strong>${$(this).data('name')}</strong> ${$(this).data('phone') ? '- ' + $(this).data('phone') : ''}`);
        $('#customer-results').removeClass('show');
        $('#customer-search').val($(this).data('name'));
    });

    $(document).on('keydown', function(e) {
        if (e.target.tagName === 'INPUT' && e.target.id !== 'barcode-input') return;
        if (e.key === 'F1') { e.preventDefault(); $('#btn-cash').click(); }
        if (e.key === 'F2') { e.preventDefault(); $('#btn-debt').click(); }
        if (e.key === 'F3') { e.preventDefault(); $('#btn-hold').click(); }
    });

    $(document).click(function(e) {
        if (!$(e.target).closest('.search-box').length) {
            $('.search-results').removeClass('show');
        }
    });
});
