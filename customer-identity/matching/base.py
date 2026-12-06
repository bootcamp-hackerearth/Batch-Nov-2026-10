class BaseMatcher:
    def __init__(self, matcher_name: str) -> None:
        self.matcher_name = matcher_name

    def summary(self) -> str:
        return f"Matcher({self.matcher_name})"
