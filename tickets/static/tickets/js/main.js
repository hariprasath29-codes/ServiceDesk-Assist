document.addEventListener('DOMContentLoaded', () => {
    // 1. Login / Signup tab toggle on the Auth page
    const tabButtons = document.querySelectorAll('.auth-tab');
    const authPanels = document.querySelectorAll('.auth-panel');

    tabButtons.forEach((button) => {
        button.addEventListener('click', () => {
            const targetId = button.dataset.tabTarget;

            tabButtons.forEach((btn) => {
                const isActive = btn === button;
                btn.classList.toggle('active', isActive);
                btn.setAttribute('aria-selected', isActive ? 'true' : 'false');
            });

            authPanels.forEach((panel) => {
                panel.classList.toggle('active', panel.id === targetId);
            });
        });
    });

    // 1b. Show / Hide Password toggle buttons
    const togglePasswordButtons = document.querySelectorAll('.toggle-password');

    togglePasswordButtons.forEach((button) => {
        button.addEventListener('click', () => {
            const input = document.getElementById(button.dataset.target);
            if (!input) {
                return;
            }
            const isHidden = input.type === 'password';
            input.type = isHidden ? 'text' : 'password';
            button.textContent = isHidden ? 'Hide' : 'Show';
            button.setAttribute('aria-label', isHidden ? 'Hide password' : 'Show password');
        });
    });

    // 2. Live client-side search, filtering & clickable KPI stat cards on the Dashboard
    const searchFilter = document.getElementById('filter-search');
    const priorityFilter = document.getElementById('filter-priority');
    const statusFilter = document.getElementById('filter-status');
    const ticketCards = document.querySelectorAll('.ticket-card');
    const visibleCountEl = document.getElementById('visible-count');
    const noMatchesEl = document.getElementById('no-filter-matches');
    const resetBtn = document.getElementById('reset-filters');
    const clearInlineBtn = document.getElementById('clear-filters-inline');
    const statShortcutBtns = document.querySelectorAll('[data-status-shortcut]');

    function syncActiveStatCard(selectedStatus) {
        statShortcutBtns.forEach((btn) => {
            btn.classList.toggle('stat-active', btn.dataset.statusShortcut === selectedStatus);
        });
    }

    function applyTicketFilters() {
        if (!statusFilter) {
            return;
        }

        const query = searchFilter ? searchFilter.value.trim().toLowerCase() : '';
        const selectedPriority = priorityFilter ? priorityFilter.value : 'All';
        const selectedStatus = statusFilter.value;
        let visibleCount = 0;

        ticketCards.forEach((card) => {
            const matchesPriority =
                selectedPriority === 'All' || card.dataset.priority === selectedPriority;
            const matchesStatus =
                selectedStatus === 'All' || card.dataset.status === selectedStatus;
            const searchHaystack = card.dataset.search || '';
            const matchesSearch = !query || searchHaystack.includes(query);

            const shouldShow = matchesPriority && matchesStatus && matchesSearch;
            card.classList.toggle('hidden', !shouldShow);

            if (shouldShow) {
                visibleCount += 1;
            }
        });

        if (visibleCountEl) {
            visibleCountEl.textContent = String(visibleCount);
        }

        const hasActiveFilter = query !== '' || selectedPriority !== 'All' || selectedStatus !== 'All';
        if (clearInlineBtn) {
            clearInlineBtn.classList.toggle('hidden', !hasActiveFilter);
        }

        syncActiveStatCard(selectedStatus);

        if (noMatchesEl && ticketCards.length > 0) {
            noMatchesEl.classList.toggle('hidden', visibleCount > 0);
        }
    }

    function resetAllFilters() {
        if (searchFilter) searchFilter.value = '';
        if (priorityFilter) priorityFilter.value = 'All';
        if (statusFilter) statusFilter.value = 'All';
        applyTicketFilters();
    }

    if (statusFilter) {
        statusFilter.addEventListener('change', applyTicketFilters);
        if (priorityFilter) {
            priorityFilter.addEventListener('change', applyTicketFilters);
        }
        if (searchFilter) {
            searchFilter.addEventListener('input', applyTicketFilters);
        }
        syncActiveStatCard(statusFilter.value);
    }

    statShortcutBtns.forEach((btn) => {
        btn.addEventListener('click', () => {
            if (!statusFilter) return;
            statusFilter.value = btn.dataset.statusShortcut || 'All';
            applyTicketFilters();
        });
    });

    if (resetBtn) {
        resetBtn.addEventListener('click', resetAllFilters);
    }
    if (clearInlineBtn) {
        clearInlineBtn.addEventListener('click', resetAllFilters);
    }

    // 3. Live character counter on the ticket description textarea
    const descriptionField = document.getElementById('ticket-description');
    const charCounter = document.getElementById('char-counter');

    if (descriptionField && charCounter) {
        const maxLength = parseInt(descriptionField.dataset.maxlength || '500', 10);

        const updateCounter = () => {
            const currentLength = descriptionField.value.length;
            charCounter.textContent = `${currentLength} / ${maxLength} characters`;

            charCounter.classList.toggle('warning', currentLength >= maxLength * 0.85 && currentLength < maxLength);
            charCounter.classList.toggle('limit', currentLength >= maxLength);
        };

        descriptionField.addEventListener('input', updateCounter);
        updateCounter();
    }

    // 4. Confirmation popup before IT Staff marks a ticket as Resolved
    const staffUpdateForm = document.getElementById('staff-update-form');
    const statusSelect = document.getElementById('staff-status');

    if (staffUpdateForm && statusSelect) {
        staffUpdateForm.addEventListener('submit', (event) => {
            const currentStatus = staffUpdateForm.dataset.currentStatus;
            const nextStatus = statusSelect.value;

            if (nextStatus === 'Resolved' && currentStatus !== 'Resolved') {
                const confirmed = confirm(
                    'Are you sure you want to mark this ticket as Resolved?'
                );
                if (!confirmed) {
                    event.preventDefault();
                }
            }
        });
    }

    // 5. Floating Quick-Fix AI Chatbot Assistant
    const chatToggle = document.getElementById('chatbot-toggle');
    const chatPanel = document.getElementById('chatbot-panel');
    const chatClose = document.getElementById('chatbot-close');
    const chatForm = document.getElementById('chatbot-form');
    const chatInput = document.getElementById('chatbot-input');
    const chatMessages = document.getElementById('chatbot-messages');
    const chatChips = document.querySelectorAll('.chat-chip');

    const knowledgeBase = [
        {
            keys: ['wifi', 'wi-fi', 'internet', 'network'],
            reply: 'Try turning Wi-Fi off for 10 seconds, forgetting the network, and reconnecting. If corporate Wi-Fi fails, restart your laptop once and check if other sites load.',
        },
        {
            keys: ['vpn', 'remote', 'connect'],
            reply: 'Make sure your internet is working first, then sign out and sign back in to the VPN client. Double-check your MFA prompt on your phone.',
        },
        {
            keys: ['password', 'login', 'reset', 'forgot', 'locked'],
            reply: 'Use the "Forgot password?" link on any portal login page to reset your password by email. If your account is locked, submit a ticket with your username.',
        },
        {
            keys: ['printer', 'print', 'paper', 'jam'],
            reply: 'Check the printer display for paper jam or toner alerts, clear the print queue on your laptop, and confirm the correct floor printer is selected.',
        },
        {
            keys: ['slow', 'lag', 'freeze', 'laptop', 'hang'],
            reply: 'Save your work, close unused browser tabs, and restart your laptop. If disk usage stays high, attach a screenshot of Task Manager to a support ticket.',
        },
        {
            keys: ['outlook', 'email', 'mail', 'sso'],
            reply: 'Sign out of Outlook/Microsoft 365, clear cached browser cookies, and sign back in with SSO. If the loop continues, share a screenshot with IT.',
        },
        {
            keys: ['status', 'ticket', 'track'],
            reply: 'Open any ticket card from your Dashboard to see the live Status Timeline (Open → Assigned → In Progress → Resolved) and comment thread.',
        },
    ];

    function appendChatBubble(text, sender) {
        if (!chatMessages) return;
        const bubble = document.createElement('div');
        bubble.className = `chat-bubble ${sender === 'user' ? 'chat-user' : 'chat-bot'}`;
        bubble.textContent = text;
        chatMessages.appendChild(bubble);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function getBotReply(query) {
        const lower = query.toLowerCase();
        for (const item of knowledgeBase) {
            if (item.keys.some((k) => lower.includes(k))) {
                return item.reply;
            }
        }
        return 'I could not find an exact quick fix for that. Please describe the error in a support ticket (you can attach a screenshot!) so our IT team can help right away.';
    }

    function handleChatQuery(rawText) {
        const text = rawText.trim();
        if (!text) return;
        appendChatBubble(text, 'user');
        const reply = getBotReply(text);
        setTimeout(() => appendChatBubble(reply, 'bot'), 220);
    }

    if (chatToggle && chatPanel) {
        chatToggle.addEventListener('click', () => {
            chatPanel.classList.toggle('hidden');
            if (!chatPanel.classList.contains('hidden') && chatInput) {
                chatInput.focus();
            }
        });
    }

    if (chatClose && chatPanel) {
        chatClose.addEventListener('click', () => {
            chatPanel.classList.add('hidden');
        });
    }

    if (chatForm && chatInput) {
        chatForm.addEventListener('submit', (event) => {
            event.preventDefault();
            handleChatQuery(chatInput.value);
            chatInput.value = '';
        });
    }

    chatChips.forEach((chip) => {
        chip.addEventListener('click', () => {
            handleChatQuery(chip.textContent || chip.dataset.query || '');
        });
    });

    // 6. Auto-dismiss floating side toast notifications after 3.5 seconds
    const toastAlerts = document.querySelectorAll('.messages-wrap .alert');
    toastAlerts.forEach((alertEl) => {
        setTimeout(() => {
            alertEl.classList.add('toast-hide');
            setTimeout(() => alertEl.remove(), 320);
        }, 3500);
    });

    // 7. Animate circular Resolution Rate SVG ring on the Dashboard
    const ringFill = document.querySelector('.dash-ring-fill');
    if (ringFill) {
        const rate = Math.max(0, Math.min(100, parseFloat(ringFill.dataset.rate || '0')));
        ringFill.style.strokeDashoffset = '100';
        requestAnimationFrame(() => {
            setTimeout(() => {
                ringFill.style.strokeDashoffset = String(100 - rate);
            }, 80);
        });
    }

    // 8. 4-Second Cinema Split-Shutter Intro (runs ONCE on initial visit; never after logout)
    const introSplash = document.getElementById('site-intro-splash');
    const brandFly = document.getElementById('splash-brand-fly');
    const navBrand = document.querySelector('.intro-nav .hub-brand');

    // Mark intro seen when user logs out so logout returns straight to portals
    document.querySelectorAll('form[action$="/logout/"]').forEach((form) => {
        form.addEventListener('submit', () => {
            sessionStorage.setItem('hd_intro_seen', '1');
        });
    });

    if (introSplash && sessionStorage.getItem('hd_intro_seen') !== '1') {
        sessionStorage.setItem('hd_intro_seen', '1');
        document.body.classList.add('intro-playing');

        // At 2.55s: open cinema shutter doors & glide logo + title up into top-left navbar
        setTimeout(() => {
            if (brandFly && navBrand) {
                const srcRect = brandFly.getBoundingClientRect();
                const dstRect = navBrand.getBoundingClientRect();
                const srcCx = srcRect.left + srcRect.width / 2;
                const srcCy = srcRect.top + srcRect.height / 2;
                const dstCx = dstRect.left + dstRect.width / 2;
                const dstCy = dstRect.top + dstRect.height / 2;
                const dx = dstCx - srcCx;
                const dy = dstCy - srcCy;
                const scale = Math.max(0.28, Math.min(0.65, dstRect.width / Math.max(1, srcRect.width)));
                brandFly.style.transform = `translate(${dx}px, ${dy}px) scale(${scale})`;
            }
            introSplash.classList.add('is-docking');
        }, 2550);

        // At 3.65s: fully unlock scroll & remove overlay
        setTimeout(() => {
            document.body.classList.remove('intro-playing');
            introSplash.classList.add('is-hidden');
        }, 3650);
    } else if (introSplash) {
        introSplash.classList.add('is-hidden');
    }
});
