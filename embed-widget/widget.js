(function() {
    // 1. Tạo Host Element chứa Shadow DOM
    const hostDiv = document.createElement('div');
    hostDiv.id = 'ai-assistant-widget-root';
    document.body.appendChild(hostDiv);

    const shadow = hostDiv.attachShadow({ mode: 'open' });

    // 2. Inject CSS Styles vào Shadow DOM (Cách ly hoàn toàn với trang bên ngoài)
    const style = document.createElement('style');
    style.textContent = `
        .chat-bubble {
            position: fixed; bottom: 24px; right: 24px; width: 60px; height: 60px;
            border-radius: 50%; background: linear-gradient(135deg, #6366f1, #4f46e5);
            color: white; display: flex; justify-content: center; align-items: center;
            font-size: 28px; cursor: pointer; box-shadow: 0 10px 25px rgba(99, 102, 241, 0.5);
            z-index: 999999; transition: all 0.3s;
        }
        .chat-bubble:hover { transform: scale(1.1); }
        .chat-window {
            position: fixed; bottom: 96px; right: 24px; width: 380px; height: 520px;
            background: #0f172a; color: #f8fafc; border-radius: 16px;
            box-shadow: 0 20px 40px rgba(0,0,0,0.4); border: 1px solid rgba(255,255,255,0.1);
            display: none; flex-direction: column; overflow: hidden; z-index: 999999;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }
        .chat-window.open { display: flex; }
        .header { background: #1e293b; padding: 14px 18px; font-weight: bold; display: flex; justify-content: space-between; align-items: center; }
        .close-btn { cursor: pointer; font-size: 18px; }
        .body { flex: 1; padding: 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; }
        .msg { padding: 10px 14px; border-radius: 12px; font-size: 14px; max-width: 80%; line-height: 1.4; word-break: break-word; }
        .msg.user { background: #4f46e5; align-self: flex-end; color: #fff; }
        .msg.assistant { background: #334155; align-self: flex-start; color: #f8fafc; }
        .tool-badge { font-size: 11px; background: #64748b; color: #fff; padding: 2px 8px; border-radius: 4px; margin-bottom: 4px; display: inline-block; }
        .footer { padding: 12px; background: #1e293b; display: flex; gap: 8px; }
        .footer input { flex: 1; background: #0f172a; border: 1px solid #475569; border-radius: 8px; padding: 8px 12px; color: white; outline: none; }
        .footer button { background: #6366f1; color: white; border: none; border-radius: 8px; padding: 8px 14px; cursor: pointer; font-weight: bold; }
    `;
    shadow.appendChild(style);

    // 3. Tạo Cấu trúc HTML
    const widgetContainer = document.createElement('div');
    widgetContainer.innerHTML = `
        <div class="chat-bubble" id="toggleBtn">💬</div>
        <div class="chat-window" id="chatwin">
            <div class="header">
                <span>🤖 Trợ lý AI Hỗ trợ</span>
                <span class="close-btn" id="closeBtn">✕</span>
            </div>
            <div class="body" id="msgContainer">
                <div class="msg assistant">Xin chào! Tôi có thể giúp gì cho bạn trên trang web này?</div>
            </div>
            <div class="footer">
                <input type="text" id="widgetInput" placeholder="Hỏi AI...">
                <button id="widgetSendBtn">Gửi</button>
            </div>
        </div>
    `;
    shadow.appendChild(widgetContainer);

    const toggleBtn = shadow.getElementById('toggleBtn');
    const closeBtn = shadow.getElementById('closeBtn');
    const chatwin = shadow.getElementById('chatwin');
    const inputEl = shadow.getElementById('widgetInput');
    const sendBtn = shadow.getElementById('widgetSendBtn');
    const msgContainer = shadow.getElementById('msgContainer');

    toggleBtn.onclick = () => chatwin.classList.toggle('open');
    closeBtn.onclick = () => chatwin.classList.remove('open');

    function appendWidgetMsg(role, text) {
        const msgDiv = document.createElement('div');
        msgDiv.className = `msg ${role}`;
        msgDiv.innerText = text;
        msgContainer.appendChild(msgDiv);
        msgContainer.scrollTop = msgContainer.scrollHeight;
        return msgDiv;
    }

    async function handleSend() {
        const text = inputEl.value.trim();
        if (!text) return;

        appendWidgetMsg('user', text);
        inputEl.value = '';
        
        const aiMsgEl = appendWidgetMsg('assistant', 'Đang suy nghĩ...');
        const pageContext = { url: window.location.href, title: document.title };

        try {
            const res = await fetch('http://localhost:8000/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: text, page_context: pageContext })
            });

            const reader = res.body.getReader();
            const decoder = new TextDecoder();
            let fullText = "";
            let isFirstChunk = true;
            let buffer = "";

            while (true) {
                const { value, done } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split('\n');
                buffer = lines.pop() || "";

                for (const line of lines) {
                    if (line.startsWith('data: ')) {
                        const jsonStr = line.replace('data: ', '').trim();
                        if (jsonStr === '[DONE]') break;

                        try {
                            const data = JSON.parse(jsonStr);
                            if (data.type === 'tool_call') {
                                const badge = document.createElement('div');
                                badge.className = 'tool-badge';
                                badge.innerText = `⚙️ Đang gọi tool: ${data.name}...`;
                                msgContainer.insertBefore(badge, aiMsgEl);
                            } else if (data.type === 'text_delta') {
                                if (isFirstChunk) {
                                    fullText = "";
                                    isFirstChunk = false;
                                }
                                fullText += data.content;
                                aiMsgEl.innerText = fullText;
                            }
                        } catch (e) {}
                    }
                }
                msgContainer.scrollTop = msgContainer.scrollHeight;
            }
        } catch (err) {
            aiMsgEl.innerText = '❌ Lỗi kết nối AI Server!';
        }
    }

    sendBtn.onclick = handleSend;
    inputEl.onkeypress = (e) => { if (e.key === 'Enter') handleSend(); };
})();
