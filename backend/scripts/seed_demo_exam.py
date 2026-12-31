import asyncio

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Exam, ExamMode, Grade, Question


async def seed() -> None:
    async with SessionLocal() as db:
        existing = await db.scalar(
            select(Exam).where(Exam.title == "Demo Mathematics Olympiad")
        )
        if existing:
            print(f"Demo exam already exists (id={existing.id})")
            return
        questions = [
            ("Arithmetic", "What is 12 × 8?", "12 × 8 किती?", "12 × 8 कितना है?", ["84", "96", "108", "92"], 1),
            ("Arithmetic", "What is 144 ÷ 12?", "144 ÷ 12 किती?", "144 ÷ 12 कितना है?", ["10", "11", "12", "14"], 2),
            ("Geometry", "How many sides does a hexagon have?", "षट्कोनाला किती बाजू असतात?", "षट्भुज की कितनी भुजाएँ होती हैं?", ["5", "6", "7", "8"], 1),
            ("Geometry", "What is the sum of angles in a triangle?", "त्रिकोणाच्या कोनांची बेरीज किती?", "त्रिभुज के कोणों का योग कितना है?", ["90°", "180°", "270°", "360°"], 1),
            ("Patterns", "What comes next: 2, 4, 8, 16, ...?", "2, 4, 8, 16, ... नंतर कोणती संख्या येईल?", "2, 4, 8, 16, ... के बाद कौन सी संख्या आएगी?", ["18", "24", "30", "32"], 3),
        ]
        exam = Exam(
            title="Demo Mathematics Olympiad",
            subject="Mathematics",
            grade=Grade.GRADE_8,
            mode=ExamMode.ONLINE,
            duration_mins=30,
            total_marks=5,
            negative_marking=0.25,
            proctoring_enabled=True,
            is_published=True,
            questions=[
                Question(
                    section=section,
                    prompt=prompt,
                    translations={"mr":{"prompt":mr, "options":options, "explanation":""},
                                  "hi":{"prompt":hi, "options":options, "explanation":""}},
                    options=options,
                    correct_index=correct,
                    marks=1,
                )
                for section, prompt, mr, hi, options, correct in questions
            ],
        )
        db.add(exam)
        await db.commit()
        print(f"Created demo exam (id={exam.id})")


if __name__ == "__main__":
    asyncio.run(seed())
