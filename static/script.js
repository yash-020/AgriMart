document.addEventListener("DOMContentLoaded", function () {
    // 1. Auto-dismiss flash alerts smoothly
    const alerts = document.querySelectorAll(".alert");
    alerts.forEach(function (alert) {
        setTimeout(function () {
            alert.style.transition = "opacity 0.5s ease, transform 0.5s ease";
            alert.style.opacity = "0";
            alert.style.transform = "translateY(-6px)";
            setTimeout(() => alert.remove(), 500);
        }, 4000);
    });

    // 2. Front Login / Registration tab switcher
    const authTabs = document.querySelectorAll(".auth-tab");
    const authPanels = document.querySelectorAll(".auth-panel");
    authTabs.forEach(function (tab) {
        tab.addEventListener("click", function () {
            const targetId = tab.getAttribute("data-target");
            authTabs.forEach((t) => t.classList.remove("active"));
            authPanels.forEach((p) => p.classList.remove("active"));
            tab.classList.add("active");
            const targetPanel = document.getElementById(targetId);
            if (targetPanel) {
                targetPanel.classList.add("active");
            }
        });
    });

    // 3. Staggered reveal animation for cards across the project
    const cards = document.querySelectorAll(".product-card, .stat-card, .order-card, .welcome-feature-card");
    cards.forEach(function (card, index) {
        card.style.opacity = "0";
        card.style.transform = "translateY(16px)";
        setTimeout(function () {
            card.style.transition = "opacity 0.45s ease, transform 0.45s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.25s ease";
            card.style.opacity = "1";
            card.style.transform = "translateY(0)";
        }, Math.min(index * 55, 600));
    });

    // 4. Interactive Payment Option Selector on Checkout
    const paymentRadios = document.querySelectorAll('input[name="payment_method"]');
    const paymentCards = document.querySelectorAll('.payment-option-card');
    const extraBox = document.getElementById('payment-extra-box');
    const extraLabel = document.getElementById('payment-extra-label');
    const extraInput = document.getElementById('payment-extra-input');

    function updatePaymentUI() {
        const selected = document.querySelector('input[name="payment_method"]:checked');
        if (!selected || !extraBox) return;
        paymentCards.forEach((c) => c.classList.remove('active'));
        const parentCard = selected.closest('.payment-option-card');
        if (parentCard) parentCard.classList.add('active');

        const val = selected.value;
        if (val === 'Cash on Delivery (COD)') {
            extraBox.style.display = 'none';
            extraInput.required = false;
            extraInput.value = '';
        } else if (val.startsWith('UPI')) {
            extraBox.style.display = 'block';
            extraLabel.textContent = 'Enter UPI ID *';
            extraInput.placeholder = 'e.g., farmer@upi or 9876543210@ybl';
            extraInput.required = true;
        } else if (val.startsWith('Debit')) {
            extraBox.style.display = 'block';
            extraLabel.textContent = 'Card Holder Name / Last 4 Digits *';
            extraInput.placeholder = 'e.g., Rahul Sharma - XXXX 4321';
            extraInput.required = true;
        } else {
            extraBox.style.display = 'block';
            extraLabel.textContent = 'Select / Enter Bank Name *';
            extraInput.placeholder = 'e.g., State Bank of India (SBI) / HDFC Bank';
            extraInput.required = true;
        }
    }

    paymentRadios.forEach((radio) => {
        radio.addEventListener('change', updatePaymentUI);
    });
    updatePaymentUI();

});
