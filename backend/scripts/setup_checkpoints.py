"""Let the official LangGraph saver maintain its own tables and migrations."""

from langgraph.checkpoint.postgres import PostgresSaver

from app.core.config import DatabaseSettings, get_settings


def setup_checkpoints(settings: DatabaseSettings) -> None:
    with PostgresSaver.from_conn_string(settings.conninfo()) as saver:
        saver.setup()


if __name__ == "__main__":
    setup_checkpoints(get_settings())
    print("LangGraph 检查点表已初始化。")
