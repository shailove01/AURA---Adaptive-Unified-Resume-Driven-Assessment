"""Small original multiple-choice sets for timed section practice."""

from dataclasses import dataclass


@dataclass(frozen=True)
class MultipleChoiceQuestion:
    question: str
    options: tuple[str, ...]
    answer: str
    explanation: str


QUESTION_BANKS = {
    "APTITUDE": (
        MultipleChoiceQuestion(
            "A group has 64 students. The ratio of morning-shift to evening-shift students is 3:5. How many are in the morning shift?",
            ("18", "24", "32", "40"),
            "24",
            "There are 8 equal parts in total, so each part is 64 ÷ 8 = 8. The morning shift has 3 × 8 = 24 students.",
        ),
        MultipleChoiceQuestion(
            "A device costs ₹800 and its price is reduced by 15%. What is the new price?",
            ("₹620", "₹660", "₹680", "₹720"),
            "₹680",
            "15% of ₹800 is ₹120. Subtracting the reduction gives ₹800 − ₹120 = ₹680.",
        ),
        MultipleChoiceQuestion(
            "A bus travels 150 km in 2.5 hours at a steady speed. What is its speed?",
            ("50 km/h", "55 km/h", "60 km/h", "65 km/h"),
            "60 km/h",
            "Speed is distance divided by time: 150 ÷ 2.5 = 60 km/h.",
        ),
        MultipleChoiceQuestion(
            "A worker completes a job in 12 days at a constant rate. What fraction of the job is completed in 4 days?",
            ("1/4", "1/3", "1/2", "2/3"),
            "1/3",
            "The worker completes 1/12 of the job each day. In 4 days that is 4/12 = 1/3.",
        ),
        MultipleChoiceQuestion(
            "What is the next number in this sequence: 7, 12, 17, 22, …?",
            ("25", "26", "27", "28"),
            "27",
            "Each term increases by 5, so the next term is 22 + 5 = 27.",
        ),
    ),
    "REASONING": (
        MultipleChoiceQuestion(
            "What number comes next: 2, 6, 12, 20, 30, …?",
            ("36", "40", "42", "44"),
            "42",
            "The terms are consecutive products: 1×2, 2×3, 3×4, 4×5, 5×6. The next is 6×7 = 42.",
        ),
        MultipleChoiceQuestion(
            "All analysts are employees. Some employees work remotely. Which conclusion must be true?",
            (
                "All analysts work remotely.",
                "Some analysts work remotely.",
                "No analysts work remotely.",
                "Analysts are employees.",
            ),
            "Analysts are employees.",
            "The first statement directly says every analyst is an employee. The remote employees are not identified as analysts.",
        ),
        MultipleChoiceQuestion(
            "In a code, each letter is replaced by the letter two places later in the alphabet. How is GATE written?",
            ("ICVG", "HBUF", "ICUE", "JCVG"),
            "ICVG",
            "Move each letter forward by two: G→I, A→C, T→V, and E→G.",
        ),
        MultipleChoiceQuestion(
            "Which shape does not belong with the others?",
            ("Square", "Triangle", "Rectangle", "Circle"),
            "Circle",
            "A square, triangle, and rectangle have straight sides and corners. A circle does not.",
        ),
        MultipleChoiceQuestion(
            "Mira faces north, turns right, then turns left. Which direction is she facing now?",
            ("North", "East", "South", "West"),
            "North",
            "A right turn from north faces east. A left turn from east returns to north.",
        ),
    ),
}


def get_practice_question(section_type: str, sequence_number: int) -> MultipleChoiceQuestion:
    bank = QUESTION_BANKS[section_type]
    return bank[(sequence_number - 1) % len(bank)]
