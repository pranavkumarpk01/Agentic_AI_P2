# Setup Guide (LangChain simple examples + Gemini)

Works on macOS and Linux. Windows notes are at the end.

## 1. Prerequisites
- Python 3.10 or newer (`python3 --version`)
- A free Gemini API key from https://aistudio.google.com/apikey

## 2. Open the folder
```bash
cd ~/Documents/Agentic_AI_P2/langchain/simple_examples
```

## 3. Create and activate a virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 4. Install the libraries
```bash
pip install -r requirements.txt
```

## 5. Add your API key
```bash
cp .env.example .env
```
Open `.env` and replace `your_gemini_api_key_here` with your real key. Never share this file.

## 6. Run the examples
```bash
python 01_llm_calling.py
python 02_prompt_template.py
python 03_output_parser.py
python 04_human_in_loop.py        # asks you questions in the terminal
python 05_parallel_execution.py
python 06_tool_calling.py
python 07_conditional_execution.py
python 08_retry_mechanism.py
python 09_multi_agent.py
```

## 7. Troubleshooting

| Problem | Fix |
|---|---|
| `GOOGLE_API_KEY is missing` | Make sure `.env` exists in this folder and has your key. |
| `ModuleNotFoundError` | Activate the venv (`source .venv/bin/activate`), then run `pip install -r requirements.txt`. |
| `404 model not found` | Set `GEMINI_MODEL` in `.env` to a model you can use, for example `gemini-2.5-flash`. |
| `429` / rate limit | Wait a minute and try again, or use `gemini-2.5-flash-lite`. |

## Windows notes
- Create the venv with `python -m venv .venv`
- Activate it with `.venv\Scripts\activate`
- Copy the env file with `copy .env.example .env`
