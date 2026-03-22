"""Session-based conversation history manager."""
from typing import Optional
from sqlalchemy.orm import Session as DBSession
from db import crud
from utils.logger import logger


class ConversationManager:
    """Manages per-session chat history and strategy state in the database."""

    def __init__(self, db: DBSession, session_id: str):
        self.db = db
        self.session_id = session_id
        self._ensure_session()

    def _ensure_session(self) -> None:
        """Create session record if it doesn't exist."""
        existing = crud.get_session(self.db, self.session_id)
        if not existing:
            crud.upsert_session(self.db, self.session_id, chat_history=[])

    def get_history(self) -> list[dict]:
        """Return the full chat history for this session."""
        session = crud.get_session(self.db, self.session_id)
        return session.chat_history or [] if session else []

    def add_user_message(self, content: str) -> None:
        crud.append_chat_message(self.db, self.session_id, "user", content)

    def add_assistant_message(self, content: str) -> None:
        crud.append_chat_message(self.db, self.session_id, "assistant", content)

    def get_strategy_state(self) -> dict:
        """Return current strategy code + summary."""
        session = crud.get_session(self.db, self.session_id)
        if not session:
            return {}
        return {
            "python_code": session.python_code,
            "pine_script": session.pine_script,
            "strategy_name": session.strategy_name,
            "strategy_summary": session.strategy_summary,
        }

    def update_strategy(
        self,
        python_code: Optional[str] = None,
        pine_script: Optional[str] = None,
        strategy_name: Optional[str] = None,
        strategy_summary: Optional[dict] = None,
    ) -> None:
        """Persist updated strategy state."""
        updates: dict = {}
        if python_code is not None:
            updates["python_code"] = python_code
        if pine_script is not None:
            updates["pine_script"] = pine_script
        if strategy_name is not None:
            updates["strategy_name"] = strategy_name
        if strategy_summary is not None:
            updates["strategy_summary"] = strategy_summary
        if updates:
            crud.upsert_session(self.db, self.session_id, **updates)
            logger.debug(f"Session {self.session_id}: updated strategy state keys={list(updates)}")

    def clear_history(self) -> None:
        """Clear chat history for this session."""
        crud.upsert_session(self.db, self.session_id, chat_history=[])

    def build_messages_for_api(self, new_user_message: str) -> list[dict]:
        """
        Build the messages array for the Claude API call.
        Includes full history + the new user message.
        Trims to last 20 exchanges to avoid token limits.
        """
        history = self.get_history()
        # Keep last 20 messages (10 exchanges) to avoid context overflow
        if len(history) > 20:
            history = history[-20:]
        messages = list(history)
        messages.append({"role": "user", "content": new_user_message})
        return messages
