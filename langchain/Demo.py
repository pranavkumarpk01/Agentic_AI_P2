# from openai import OpenAI

# client = OpenAI()

# respone = client.chat.completion.create(
#     model = "gpt"
#     messages={
#         "role":"user",
#         "content":"Explain DeVops"
#     }
# )

# #Prompt Management
# #Different LLM Providers
# #Output Management
# #Coneecting external world
# #Tool Integration


# Response
# ->Act as a customer executive
# ->Use simple English
# ->Keep answers below 100 words

# I want you to explain about 

# Problem 1 -> Difficult to manage the Prompt 1
# Problem2 -> There was no unified way to call an LLM Model
# Problem 3 -> No proper Output Managemtn
# Problem 4 -> Tool integration was a Problem

# Langchain -> Langchain its a framework that helps developers build applciation around these models.

from langchain_core.promtps import PromptTemplate

prompt = PromptTemplate.10_agent_from_template(
    """
Explain {technology} in simple language
"""
)

output = prompt.invoke({"technology":"About Gen AI and Agentic AI"})

print(output)

