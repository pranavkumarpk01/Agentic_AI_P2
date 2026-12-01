"""
08_memory.py  -  TOPIC 9: memory and conversation history.

WHAT YOU LEARN
  The model remembers NOTHING. "Memory" means your app stores the messages
  and sends them again every turn.
    PART 1: do it by hand (so you see exactly what memory is)
    PART 2: let LangChain do it (RunnableWithMessageHistory)
    PART 3: one history per conversation (session id)
    PART 4: trimming old messages to control cost

RUN:  python 08_memory.py
"""
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.messages import HumanMessage, trim_messages
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory

from llm import get_model
from util import banner, step

model = get_model()

# ---------------------------------------------------------------------------
banner("PART 1: memory by hand (real example 1: telecom support)")
history = []                                         # the "notebook"


def chat(question: str) -> str:
    history.append(HumanMessage(question))           # 1. add the new question
    reply = model.invoke(history)                    # 2. send EVERYTHING so far
    history.append(reply)                            # 3. save the reply
    return reply.text


print("  user: I am on the Gold plan.")
print("  bot :", chat("I am on the Gold plan."))
print("  user: Cancel it.")
print("  bot :", chat("Cancel it."))                 # "it" only makes sense because of history
print(f"  messages stored so far: {len(history)}")

# ---------------------------------------------------------------------------
banner("PART 2: LangChain manages the history for you")
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful study buddy."),
    MessagesPlaceholder("history"),                  # earlier messages go here
    ("human", "{question}"),
])
chain = prompt | model | StrOutputParser()

stores: dict[str, InMemoryChatMessageHistory] = {}


def get_history(session_id: str) -> InMemoryChatMessageHistory:
    return stores.setdefault(session_id, InMemoryChatMessageHistory())


with_memory = RunnableWithMessageHistory(
    chain, get_history, input_messages_key="question", history_messages_key="history")

student_1 = {"configurable": {"session_id": "student-1"}}
print("  ", with_memory.invoke({"question": "I find recursion confusing."}, config=student_1))
print("  ", with_memory.invoke({"question": "Which topic did I just say was confusing?"}, config=student_1))

# ---------------------------------------------------------------------------
banner("PART 3: separate histories per conversation (real example 3: bank bot)")
student_2 = {"configurable": {"session_id": "student-2"}}
with_memory.invoke({"question": "I am preparing for a Kubernetes exam."}, config=student_2)

for session_id, store in stores.items():
    print(f"  {session_id}: {len(store.messages)} messages")
print("  Each session id has its own notebook. Two customers never share one.")

# ---------------------------------------------------------------------------
banner("PART 4: trimming old messages (real example 2: long study sessions)")
long_history = [HumanMessage(f"message {i}") for i in range(1, 11)]
trimmed = trim_messages(
    long_history,
    max_tokens=4,          # keep at most 4 ...
    token_counter=len,     # ... counting each message as 1 (a simple counter for the demo)
    strategy="last",       # keep the most recent ones
)
print("  before:", len(long_history), "messages")
print("  after :", [m.content for m in trimmed])
print("  A real app counts tokens, or summarises old messages instead of dropping them.")

# BREAK IT ON PURPOSE:
#   - In PART 1, remove history.append(reply). What does the bot forget?
#   - In PART 3, reuse session_id "student-1" for the second student. What leaks?
