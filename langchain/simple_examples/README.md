# LangChain Basics with Gemini (Simple Version)

Nine short examples, one per idea, using plain LangChain with Google Gemini. There is no graph here. Each step is a plain line of code, and every example prints the **state** (a dictionary we keep updating) BEFORE and AFTER each step.

Setup steps are in [setup.md](setup.md).

## Key ideas
- **Prompt template**: text with placeholders like `{topic}`.
- **Chain**: pieces joined with `|`, where the output of one piece goes into the next. Example: `prompt | llm | parser`.
- **Runnable**: any piece that you can `.invoke()`.
- **State**: a plain Python dictionary that we print at each step so you can see what changed.

## Files

| # | File | What it teaches |
|---|------|-----------------|
| 1 | `01_llm_calling.py` | Calling Gemini with `llm.invoke` |
| 2 | `02_prompt_template.py` | Filling placeholders, then calling Gemini |
| 3 | `03_output_parser.py` | Turning text into a Python object |
| 4 | `04_human_in_loop.py` | Showing a draft and waiting for your approval |
| 5 | `05_parallel_execution.py` | `RunnableParallel` runs chains at the same time |
| 6 | `06_tool_calling.py` | Gemini asks for Python functions, we run them |
| 7 | `07_conditional_execution.py` | Choosing the next chain with `if/else` |
| 8 | `08_retry_mechanism.py` | Retrying on errors or bad answers |
| 9 | `09_multi_agent.py` | A manager picks a researcher or a writer |
| - | `common.py` | Gemini setup and the `show()` helper |

## Walkthroughs

### 1. LLM calling
`llm.invoke(question)` sends the question to Gemini. We save the reply in `state["answer"]`.

### 2. Prompt template
`ChatPromptTemplate` fills `{topic}` and `{style}`. We print the filled prompt, then send those messages to Gemini.

### 3. Output parser
The LLM returns plain text. `PydanticOutputParser` checks the text and converts it into a `Movie` object.

### 4. Human in the loop
A `while` loop shows the draft. You type `yes` to finish or type feedback to try again.

### 5. Parallel execution
`RunnableParallel(pros=..., cons=..., examples=...)` runs three chains at the same time and returns a dictionary with all three answers. A final chain combines them.

### 6. Tool calling
`bind_tools` tells Gemini about `add_numbers` and `get_weather`. When Gemini asks for a tool, we run it and send the result back in a `ToolMessage`. We repeat until Gemini answers with text.

### 7. Conditional execution
`classify_chain` gives a category. A plain `if/elif/else` decides which chain runs next.

### 8. Retry mechanism
A `while` loop tries again if there is an API error or the answer is not a number from 1 to 10. It stops after `max_attempts`.
You can also use LangChain's built-in retry: `llm.with_retry(stop_after_attempt=3)`.

### 9. Multi-agent system
A supervisor chain reads the task and what is already done, then picks `researcher`, `writer` or `finish`. The loop calls that helper and saves its output in the state. `steps` is a safety limit.

## Run order
Run 1 to 9 in order. Each file builds on the one before it.
