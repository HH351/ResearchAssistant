from openai import OpenAI

client = OpenAI(
  base_url="http://localhost:3001/proxy/openrouter/v1",
  api_key="sk-gEGHDcf2jnwUicvXI1hLwRTG4l3_ww-h3ieR9MWP4Ma6sXsX",
)

completion = client.chat.completions.create(
  model="google/gemma-3-27b-it:free",
  messages=[
              {
                "role": "user",
                "content": "What is the meaning of life?"
              }
            ]
)
print(completion.choices[0].message.content)