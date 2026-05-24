/* ============================================================
   Dashboard — Live data simulation and counter animations
   ============================================================ */
(function () {
    // Animate counting up
    function animateValue(el, start, end, duration, prefix, suffix) {
        prefix = prefix || '';
        suffix = suffix || '';
        const range = end - start;
        const startTime = performance.now();
        function step(now) {
            const elapsed = now - startTime;
            const progress = Math.min(elapsed / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);       // ease-out cubic
            const current = start + range * eased;
            el.textContent = prefix + (Number.isInteger(end) ? Math.floor(current) : current.toFixed(2)) + suffix;
            if (progress < 1) requestAnimationFrame(step);
        }
        requestAnimationFrame(step);
    }

    // Start stat animations after a delay
    setTimeout(() => {
        const portfolio = document.getElementById('statPortfolio');
        const alerts    = document.getElementById('statAlerts');
        const trades    = document.getElementById('statTrades');
        if (portfolio) animateValue(portfolio, 0, 284753.42, 2000, '$', '');
        if (alerts)    animateValue(alerts,    0, 47,        1500, '',  '');
        if (trades)    animateValue(trades,    0, 12,        1200, '',  '');
    }, 800);

    // Simulated whale feed data
    const whaleData = [
        { coin: 'BTC',  action: 'Whale moved',  amount: '2,400 BTC',    type: 'buy'  },
        { coin: 'ETH',  action: 'Large sell-off',amount: '45,000 ETH',  type: 'sell' },
        { coin: 'SOL',  action: 'Accumulation',  amount: '890,000 SOL', type: 'buy'  },
        { coin: 'DOGE', action: 'Wallet transfer',amount:'12M DOGE',    type: 'buy'  },
        { coin: 'BNB',  action: 'Whale exit',    amount: '18,500 BNB',  type: 'sell' },
        { coin: 'XRP',  action: 'Mega buy',      amount: '55M XRP',     type: 'buy'  },
        { coin: 'ADA',  action: 'Stake unlock',  amount: '8M ADA',      type: 'sell' },
        { coin: 'AVAX', action: 'DeFi deposit',  amount: '120K AVAX',   type: 'buy'  },
    ];

    const feedList = document.getElementById('feedList');
    if (feedList) {
        let idx = 0;
        function addFeedItem() {
            const d = whaleData[idx % whaleData.length];
            const item = document.createElement('div');
            item.className = 'feed-item';
            item.innerHTML = `
                <span class="feed-coin">${d.coin}</span>
                <span class="feed-action">${d.action}</span>
                <span class="feed-amount ${d.type}">${d.amount}</span>
            `;
            feedList.prepend(item);

            // Keep max 6 items
            while (feedList.children.length > 6) {
                feedList.removeChild(feedList.lastChild);
            }
            idx++;
        }

        // Initial load
        setTimeout(() => {
            for (let i = 0; i < 4; i++) {
                setTimeout(() => addFeedItem(), i * 200);
            }
        }, 1200);

        // Continuous feed
        setInterval(addFeedItem, 4000);
    }
})();
