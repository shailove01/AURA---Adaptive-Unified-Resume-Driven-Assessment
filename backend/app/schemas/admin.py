from pydantic import BaseModel


class AdminDashboardResponse(BaseModel):
    total_users: int
    active_users: int
    total_interviews: int
    active_interviews: int
    completed_interviews: int
    total_answered_turns: int
    average_score: float | None