// 股票智能助手前端应用 - 核心功能版
class StockAssistant {
    constructor() {
        this.apiBase = '';
        this.init();
    }

    init() {
        this.updateTime();
        this.checkSystemStatus();
        setInterval(() => this.updateTime(), 1000);
        setInterval(() => this.checkSystemStatus(), 30000);
    }

    updateTime() {
        const now = new Date();
        const timeString = now.toLocaleString('zh-CN', {
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit'
        });
        document.getElementById('current-time').textContent = timeString;
    }

    async checkSystemStatus() {
        try {
            const response = await fetch(`${this.apiBase}/health`);
            if (response.ok) {
                document.getElementById('api-status').textContent = '正常';
                document.getElementById('api-status').className = 'text-green-500';
                document.getElementById('db-status').textContent = '正常';
                document.getElementById('db-status').className = 'text-green-500';
                document.getElementById('last-update').textContent = '刚刚';
            } else {
                throw new Error('API响应异常');
            }
        } catch (error) {
            document.getElementById('api-status').textContent = '异常';
            document.getElementById('api-status').className = 'text-red-500';
            document.getElementById('db-status').textContent = '异常';
            document.getElementById('db-status').className = 'text-red-500';
            document.getElementById('last-update').textContent = '检查失败';
        }
    }

    // 核心功能1：查询持仓
    async queryHoldings() {
        try {
            const response = await fetch(`${this.apiBase}/holdings`);
            if (response.ok) {
                const data = await response.json();
                this.displayHoldings(data.data || []);
            } else {
                throw new Error('查询持仓失败');
            }
        } catch (error) {
            this.displayError('holdings-content', '查询持仓失败: ' + error.message);
        }
    }

    // 显示持仓信息
    displayHoldings(holdings) {
        const container = document.getElementById('holdings-content');
        if (!holdings || holdings.length === 0) {
            container.innerHTML = '<div class="text-gray-500 text-center">暂无持仓</div>';
            return;
        }

        let html = '<div class="space-y-3">';
        holdings.forEach(holding => {
            const totalValue = (holding.qty * holding.avg_cost).toFixed(2);
            html += `
                <div class="border border-gray-200 rounded-lg p-3">
                    <div class="flex justify-between items-center">
                        <div class="font-semibold text-lg">${holding.ticker}</div>
                        <div class="text-sm text-gray-600">${holding.qty} 股</div>
                    </div>
                    <div class="text-sm text-gray-600 mt-1">
                        均价: $${holding.avg_cost} | 总值: $${totalValue}
                    </div>
                </div>
            `;
        });
        html += '</div>';
        container.innerHTML = html;
    }

    // 显示错误信息
    displayError(containerId, message) {
        const container = document.getElementById(containerId);
        container.innerHTML = `<div class="text-red-500 text-center">${message}</div>`;
    }

    // 显示交易模态框
    showTradeModal() {
        const modal = document.getElementById('trade-modal');
        
        // 清空输入框
        document.getElementById('trade-ticker').value = '';
        document.getElementById('trade-qty').value = '';
        document.getElementById('trade-price').value = '';
        
        // 重置交易类型为买入
        document.getElementById('trade-type').value = 'buy';
        
        modal.classList.remove('hidden');
    }

    // 隐藏交易模态框
    hideTradeModal() {
        document.getElementById('trade-modal').classList.add('hidden');
    }

    // 智能识别股票代码
    async identifyTicker() {
        const input = document.getElementById('trade-ticker').value.trim();
        if (!input) {
            alert('请先输入公司名称或股票代码');
            return;
        }

        const suggestionDiv = document.getElementById('ticker-suggestion');
        suggestionDiv.innerHTML = '<div class="text-blue-600"><i class="fas fa-spinner fa-spin mr-1"></i>正在识别...</div>';
        suggestionDiv.classList.remove('hidden');

        try {
            const response = await fetch(`${this.apiBase}/identify-ticker`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    text: input
                })
            });

            if (response.ok) {
                const result = await response.json();
                if (result.ticker) {
                    suggestionDiv.innerHTML = `
                        <div class="text-green-600">
                            <i class="fas fa-check mr-1"></i>识别成功：${result.ticker} (${result.company_name || '未知公司'})
                        </div>
                    `;
                    // 自动填入识别出的股票代码
                    document.getElementById('trade-ticker').value = result.ticker;
                } else {
                    suggestionDiv.innerHTML = `
                        <div class="text-yellow-600">
                            <i class="fas fa-exclamation-triangle mr-1"></i>未找到匹配的股票代码
                        </div>
                    `;
                }
            } else {
                throw new Error('识别失败');
            }
        } catch (error) {
            suggestionDiv.innerHTML = `
                <div class="text-red-600">
                    <i class="fas fa-times mr-1"></i>识别失败：${error.message}
                </div>
            `;
        }
    }

    // 核心功能2&3：记录交易（买入/卖出）
    async recordTrade() {
        const ticker = document.getElementById('trade-ticker').value.trim();
        const qty = parseFloat(document.getElementById('trade-qty').value);
        const price = parseFloat(document.getElementById('trade-price').value);
        const type = document.getElementById('trade-type').value;

        if (!ticker || !qty || !price) {
            alert('请填写完整的交易信息');
            return;
        }

        try {
            const response = await fetch(`${this.apiBase}/trade`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    ticker: ticker.toUpperCase(),
                    qty: qty,
                    price: price,
                    side: type
                })
            });

            if (response.ok) {
                const result = await response.json();
                alert('交易记录成功！');
                this.hideTradeModal();
                
                // 刷新持仓信息
                this.queryHoldings();
                
                // 显示交易记录
                this.displayTradeRecord(type, ticker, qty, price);
                
                // 清空识别提示
                document.getElementById('ticker-suggestion').classList.add('hidden');
            } else {
                const error = await response.json();
                throw new Error(error.message || '记录交易失败');
            }
        } catch (error) {
            alert('记录交易失败: ' + error.message);
        }
    }

    // 显示交易记录
    displayTradeRecord(type, ticker, qty, price) {
        const container = document.getElementById('trades-content');
        const now = new Date().toLocaleString('zh-CN');
        const typeText = type === 'buy' ? '买入' : '卖出';
        const typeColor = type === 'buy' ? 'text-green-600' : 'text-red-600';
        
        const tradeHtml = `
            <div class="border border-gray-200 rounded-lg p-3 mb-3">
                <div class="flex justify-between items-center">
                    <div class="font-semibold ${typeColor}">${typeText} ${ticker}</div>
                    <div class="text-sm text-gray-600">${now}</div>
                </div>
                <div class="text-sm text-gray-600 mt-1">
                    数量: ${qty} 股 | 价格: $${price}/股 | 总额: $${(qty * price).toFixed(2)}
                </div>
            </div>
        `;
        
        // 如果容器是默认提示，清空它
        if (container.innerHTML.includes('交易记录将显示在这里')) {
            container.innerHTML = '';
        }
        
        // 在开头插入新交易记录
        container.insertAdjacentHTML('afterbegin', tradeHtml);
    }
}

// 全局函数
function queryHoldings() {
    stockAssistant.queryHoldings();
}

function showTradeModal() {
    stockAssistant.showTradeModal();
}

function hideTradeModal() {
    stockAssistant.hideTradeModal();
}

function recordTrade() {
    stockAssistant.recordTrade();
}

function identifyTicker() {
    stockAssistant.identifyTicker();
}

// 初始化应用
let stockAssistant;
document.addEventListener('DOMContentLoaded', () => {
    stockAssistant = new StockAssistant();
});
