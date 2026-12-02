"""Build the local Chroma index from the synthetic development cases."""
import _path  # noqa: F401
from sar_assistant.config import get_settings
from sar_assistant.index import build_index

if __name__ == "__main__":
    settings = get_settings()
    count = build_index(settings)
    print(f"Indexed {count} evidence chunks into {settings.index_dir} "
          f"(collection {settings.collection}).")
