from pydantic import BaseModel
from typing import List

class UserProfileIn(BaseModel):
    age: int
    gender: str
    known_allergies: str
    current_medications: str
    health_conditions: str
    lifestyle: str
    goals: str

class Recommendation(BaseModel):
    recommendation: str
    health_benefit: str
    internal_system: str
    expected_results: str
    confidence_score: str
