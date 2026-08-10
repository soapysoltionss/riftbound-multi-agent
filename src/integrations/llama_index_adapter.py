try:
    import llama_index
except Exception:
    llama_index = None


class LlamaIndexAdapter:
    def __init__(self):
        pass

    def call(self, prompt: str) -> str:
        # Placeholder for local LlamaIndex usage
        return ""
