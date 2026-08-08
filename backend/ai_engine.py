import json
import asyncio
from openai import AsyncOpenAI
from tools import TOOLS_SCHEMA, AVAILABLE_FUNCTIONS
from rag_engine import query_rag

async def run_ai_agent_stream(user_message: str, page_context: dict, api_key: str):
    client = AsyncOpenAI(api_key=api_key)
    
    # 1. Tra cứu RAG
    retrieved_docs = query_rag(user_message)
    
    # 2. Xây dựng System Prompt với Context
    system_prompt = f"""Bạn là Trợ lý AI thông minh tích hợp trên Website.
Hãy hỗ trợ người dùng một cách lịch sự, chính xác và súc tích.

Bối cảnh trang web người dùng đang xem:
- URL: {page_context.get('url', 'Không xác định')}
- Tiêu đề trang: {page_context.get('title', 'Không xác định')}

Dữ liệu tri thức tra cứu từ tài liệu nội bộ (RAG):
{retrieved_docs if retrieved_docs else 'Không có dữ liệu liên quan'}

Quy tắc:
- Hãy sử dụng công cụ (Tool Calling) khi cần tính toán hoặc hỏi thời tiết.
- Nếu câu hỏi liên quan đến nội dung tài liệu, hãy ưu tiên thông tin trong phần RAG.
"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message}
    ]

    # Vòng lặp suy luận ReAct
    response = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        tools=TOOLS_SCHEMA,
        tool_choice="auto",
        stream=True
    )

    tool_calls_buffer = []
    
    async for chunk in response:
        delta = chunk.choices[0].delta
        
        # Nếu LLM stream văn bản trả lời trực tiếp
        if delta.content:
            payload = json.dumps({"type": "text_delta", "content": delta.content}, ensure_ascii=False)
            yield f"data: {payload}\n\n"

        # Tích lũy yêu cầu Tool Calling
        if delta.tool_calls:
            for tc in delta.tool_calls:
                idx = tc.index
                while len(tool_calls_buffer) <= idx:
                    tool_calls_buffer.append({
                        "id": "",
                        "name": "",
                        "arguments": ""
                    })
                if tc.id:
                    tool_calls_buffer[idx]["id"] = tc.id
                if tc.function and tc.function.name:
                    tool_calls_buffer[idx]["name"] = tc.function.name
                if tc.function and tc.function.arguments:
                    tool_calls_buffer[idx]["arguments"] += tc.function.arguments

    # Nếu LLM quyết định gọi Tool
    if tool_calls_buffer:
        # Báo về cho UI hiển thị Badge Tooling
        for tool in tool_calls_buffer:
            func_name = tool["name"]
            func_args = tool["arguments"]
            
            yield f"data: {json.dumps({'type': 'tool_call', 'name': func_name})}\n\n"
            
            # Thực thi Function Python tương ứng
            if func_name in AVAILABLE_FUNCTIONS:
                try:
                    kw_args = json.loads(func_args)
                    tool_result = AVAILABLE_FUNCTIONS[func_name](**kw_args)
                except Exception as e:
                    tool_result = f"Lỗi thực thi tool: {str(e)}"
            else:
                tool_result = "Không tìm thấy công cụ yêu cầu."

            # Append lịch sử hội thoại cho LLM đọc kết quả Tool
            messages.append({
                "role": "assistant",
                "tool_calls": [{
                    "id": tool["id"],
                    "type": "function",
                    "function": {"name": func_name, "arguments": func_args}
                }]
            })
            messages.append({
                "role": "tool",
                "tool_call_id": tool["id"],
                "content": str(tool_result)
            })

        # Gọi LLM lần 2 để tổng hợp câu trả lời cuối cùng cho User
        second_response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            stream=True
        )

        async for chunk in second_response:
            if chunk.choices[0].delta.content:
                content = chunk.choices[0].delta.content
                payload = json.dumps({"type": "text_delta", "content": content}, ensure_ascii=False)
                yield f"data: {payload}\n\n"

    # Kết thúc Stream
    yield "data: [DONE]\n\n"
