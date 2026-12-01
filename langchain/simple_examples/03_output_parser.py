# 03 - Output parser
# Gemini returns text. A parser turns that text into a Python object we can use.
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from common import get_llm, show


class Movie(BaseModel):
    title: str = Field(description="name of the movie")
    year: int = Field(description="release year")
    genre: str = Field(description="main genre")


llm = get_llm(temperature=0)
parser = PydanticOutputParser(pydantic_object=Movie)
prompt = ChatPromptTemplate.from_messages([
    ("human", "Suggest one famous {genre} movie.\n{format_instructions}"),
])

state = {"genre": "science fiction", "raw_output": "", "movie": {}}
show("BEFORE", state)

# Step 1: ask Gemini (we get plain text back)
response = (prompt | llm).invoke({
    "genre": state["genre"],
    "format_instructions": parser.get_format_instructions(),
})
state["raw_output"] = response.content
show("AFTER LLM call (plain text)", state)

# Step 2: parse the text into a Movie object
movie = parser.parse(state["raw_output"])
state["movie"] = movie.model_dump()
show("AFTER parsing", state)
