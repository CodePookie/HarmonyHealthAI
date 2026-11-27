from pydantic import BaseModel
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
    rationale: str
    category: str
    notes: str
