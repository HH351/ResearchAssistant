## Text Summarization API (SSE Streaming)

### Generate Summary with Real-Time Streaming

**POST** `/api/v1/summary`

Generate stylized summary with **Server-Sent Events (SSE) streaming** for real-time feedback. Perfect for web applications where you want to display the summary as it's being generated (similar to ChatGPT).

**Supported Styles:**

- **blog** (博客风): Conversational, engaging, accessible tone with vivid examples
- **beginner** (小白风): Beginner-friendly explanations avoiding technical jargon
- **professional** (专业风): Formal academic tone with precise terminology

**Automatic Language Detection:**

- Input text is analyzed using CJK character ratio (>30% CJK = Chinese)
- Output summary language matches detected input language
- Manual override available via `language` parameter

---

### SSE Event Types

The endpoint streams four types of events:

1. **status** - Progress updates during workflow

   ```json
   {"message": "Detecting language and building prompts..."}
   ```

2. **chunk** - Text chunks as summary is generated (real-time)

   ```json
   {"text": "嘿，"}
   ```

3. **complete** - Final event with full summary and metadata

   ```json
   {
     "summary": "完整的摘要内容...",
     "metadata": {
       "timestamp": "2025-11-15T10:30:15.123456",
       "original_length": 45,
       "summary_length": 287,
       "OPENAI_MODEL": "gemini-2.5-flash",
       "tokens_used": null
     }
   }
   ```

4. **error** - Error occurred during generation

   ```json
   {"error": "validation_error", "message": "Text length must be..."}
   ```

---

### JavaScript/TypeScript Example (Web Frontend)

```javascript
const eventSource = new EventSource('/api/v1/summary', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({
    text: "深度学习是机器学习的一个分支，它使用多层神经网络来学习数据的表示。",
    style: "blog"
  })
});

let summary = "";

// Listen for status updates
eventSource.addEventListener('status', (e) => {
  const data = JSON.parse(e.data);
  console.log('📌 Status:', data.message);
  // Update UI: document.getElementById('status').textContent = data.message;
});

// Listen for streaming chunks (real-time text generation)
eventSource.addEventListener('chunk', (e) => {
  const data = JSON.parse(e.data);
  summary += data.text;

  // Update UI in real-time (like ChatGPT)
  document.getElementById('output').textContent = summary;
});

// Listen for completion
eventSource.addEventListener('complete', (e) => {
  const data = JSON.parse(e.data);
  console.log('✅ Complete!', data.metadata);
  console.log('Full summary:', data.summary);
  eventSource.close();
});

// Listen for errors
eventSource.addEventListener('error', (e) => {
  const data = JSON.parse(e.data);
  console.error('❌ Error:', data.message);
  eventSource.close();
});
```

---

### Python Example (Backend/Scripts)

```python
import requests
import json

API_URL = "http://localhost:8000/api/v1"

# Send POST request with streaming
response = requests.post(
    f"{API_URL}/summary",
    json={
        "text": "深度学习是机器学习的一个分支，它使用多层神经网络来学习数据的表示。",
        "style": "blog"
    },
    stream=True  # Enable streaming
)

summary = ""
event_type = None

# Parse SSE stream
for line in response.iter_lines():
    if line:
        line = line.decode('utf-8')

        if line.startswith('event:'):
            event_type = line.split(':', 1)[1].strip()

        elif line.startswith('data:'):
            data = json.loads(line.split(':', 1)[1].strip())

            if event_type == 'status':
                print(f"📌 {data['message']}")

            elif event_type == 'chunk':
                # Print chunks in real-time
                print(data['text'], end='', flush=True)
                summary += data['text']

            elif event_type == 'complete':
                print(f"\n\n✅ Complete!")
                print(f"Full summary: {data['summary']}")
                print(f"Metadata: {data['metadata']}")

            elif event_type == 'error':
                print(f"\n❌ Error: {data['message']}")
```

---

### curl Example (View Raw SSE Stream)

```bash
curl -X POST http://localhost:8000/api/v1/summary \
  -H "Content-Type: application/json" \
  -d '{
    "text": "深度学习是机器学习的一个分支，它使用多层神经网络来学习数据的表示。",
    "style": "blog"
  }' \
  -N
```

**Raw SSE Output:**

```
event: status
data: {"message": "Validating input..."}

event: status
data: {"message": "Detecting language and building prompts..."}

event: status
data: {"message": "Language detected: zh"}

event: status
data: {"message": "Generating summary..."}

event: chunk
data: {"text": "嘿，"}

event: chunk
data: {"text": "你有没有想过"}

event: chunk
data: {"text": "计算机是如何理解图像和语音的呢？"}

event: chunk
data: {"text": "这其实就是深度学习的魔力！"}

event: complete
data: {"summary": "嘿，你有没有想过计算机是如何理解图像和语音的呢？...", "metadata": {...}}
```

---

### Request Parameters

| Parameter  | Type   | Required | Description                                                  |
| ---------- | ------ | -------- | ------------------------------------------------------------ |
| `text`     | string | Yes      | Input text to summarize (10-200000 characters, auto-truncated if exceeds limit) |
| `style`    | string | Yes      | Summary style: `blog`, `beginner`, or `professional`         |
| `language` | string | No       | Override auto-detection: `zh` (Chinese) or `en` (English)    |

---

### English Input Example

```bash
curl -X POST http://localhost:8000/api/v1/summary \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Deep learning is a branch of machine learning that uses multi-layer neural networks to learn data representations.",
    "style": "professional"
  }' \
  -N
```

**SSE Stream Output:**

```
event: status
data: {"message": "Validating input..."}

event: status
data: {"message": "Language detected: en"}

event: chunk
data: {"text": "Deep learning"}

event: chunk
data: {"text": " employs hierarchical"}

event: chunk
data: {"text": " neural architectures..."}

event: complete
data: {"summary": "Deep learning employs hierarchical neural architectures...", "metadata": {...}}
```

---

### Error Handling

All errors are returned as SSE `error` events:

**Validation Error (422):**

```
event: error
data: {"error": "validation_error", "message": "Text length must be at least 10 characters"}
```

> **Note:** Text exceeding 200000 characters will be automatically truncated, not rejected.

**LLM API Error (503):**

```
event: error
data: {"error": "llm_api_error", "message": "LLM API call failed: ..."}
```

**Internal Error (500):**

```
event: error
data: {"error": "internal_error", "message": "An unexpected error occurred"}
```

---

### Constraints

- **Text length**: 10-200000 characters (text exceeding 200000 will be auto-truncated to first 200000 characters)
- **Valid styles**: `blog`, `beginner`, `professional`
- **Streaming duration**: Typically 2-5 seconds for standard text (longer for very long texts)
- **Response format**: `text/event-stream` (SSE protocol)
- **Streaming speed**: Uniform character-by-character output (configurable via `STREAMING_CHUNK_SIZE` env variable, default: 2 chars/chunk)

---

### Why SSE Streaming?

✅ **Real-time feedback** - Users see summary being generated (like ChatGPT)
✅ **Uniform output speed** - Character-level buffering ensures smooth typewriter effect (no bursts)
✅ **Better UX** - No loading spinner, just progressive content
✅ **Standard protocol** - Browser native `EventSource` API support
✅ **Simple implementation** - No WebSocket complexity
✅ **Mobile-friendly** - Works on all modern browsers and mobile devices

