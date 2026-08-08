document.addEventListener('DOMContentLoaded', () => {
    const userInput = document.getElementById('userInput');
    const sendBtn = document.getElementById('sendBtn');
    const chatMessages = document.getElementById('chatMessages');

    function appendMessage(role, text) {
        const msgDiv = document.createElement('div');
        msgDiv.className = `message ${role}`;
        
        const avatar = document.createElement('div');
        avatar.className = 'avatar';
        avatar.innerText = role === 'user' ? '👤' : '🤖';

        const content = document.createElement('div');
        content.className = 'message-content';
        content.innerText = text;

        msgDiv.appendChild(avatar);
        msgDiv.appendChild(content);

        chatMessages.appendChild(msgDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        return content;
    }

    async function handleSend() {
        const text = userInput.value.trim();
        if (!text) return;

        appendMessage('user', text);
        userInput.value = '';

        const aiContentEl = appendMessage('assistant', 'Đang suy nghĩ...');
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
                                badge.innerText = `⚙️ Đang thực thi công cụ: ${data.name}...`;
                                aiContentEl.parentElement.insertBefore(badge, aiContentEl);
                            } else if (data.type === 'text_delta') {
                                if (isFirstChunk) {
                                    fullText = "";
                                    isFirstChunk = false;
                                }
                                fullText += data.content;
                                aiContentEl.innerText = fullText;
                            }
                        } catch (e) {}
                    }
                }
                chatMessages.scrollTop = chatMessages.scrollHeight;
            }
        } catch (err) {
            aiContentEl.innerText = '❌ Lỗi kết nối đến máy chủ AI!';
        }
    }

    sendBtn.addEventListener('click', handleSend);
    userInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') handleSend();
    });
});
