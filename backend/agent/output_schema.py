from pydantic import BaseModel, Field
from typing import List, Optional, Literal, Dict

class Section(BaseModel):
    title: str
    bullets: List[str] = Field(default_factory=list)
    body_md: Optional[str] = None

class TutorAnswer(BaseModel):
    mode: Literal["ask","answer"] = "answer"          # "ask" = ask clarifying Qs first
    summary: Optional[str] = None
    sections: List[Section] = Field(default_factory=list)
    steps: List[str] = Field(default_factory=list)
    examples: List[str] = Field(default_factory=list)
    quiz: List[Dict[str, List[str]]] = Field(default_factory=list)  # optional
    ssml: Optional[str] = None                        # voice-ready SSML
