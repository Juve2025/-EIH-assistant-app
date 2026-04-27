try:
    from .manus_client import create_task
    from .prompt_engine import PromptEngine
except ImportError:
    from manus_client import create_task
    from prompt_engine import PromptEngine

prompt = PromptEngine()


def route_query(user_input, file_ids=None):
    text = user_input.lower()

    # INVESTMENT
    if any(word in text for word in ["invest", "investment", "fund", "capital"]):
        return create_task(
            message_text=prompt.investment(user_input)
        )

    # RISK
    if "risk" in text:
        return create_task(
            message_text=prompt.risk(user_input)
        )

    # REPORT
    if "report" in text:
        return create_task(
            message_text=prompt.report(user_input)
        )

    # DEFAULT
    return create_task(
        message_text=prompt.research(user_input)
    )
