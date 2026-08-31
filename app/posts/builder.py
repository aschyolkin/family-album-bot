from app.ai.schemas import GeneratedPost
from app.utils import format_date_ru


def build_publication_text(event_date, generated: GeneratedPost) -> str:
    milestone = f"\n\n🏆 {generated.milestone_description}" if generated.milestone else ""
    text = f"{format_date_ru(event_date)}\n\n{generated.caption}{milestone}"
    return text[:1024].rstrip()


def replace_body(event_date, user_text: str) -> str:
    clean = user_text.strip()
    prefix = format_date_ru(event_date)
    if clean.startswith(prefix):
        return clean[:1024].rstrip()
    return f"{prefix}\n\n{clean}"[:1024].rstrip()

