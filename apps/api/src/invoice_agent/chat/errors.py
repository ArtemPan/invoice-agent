class ChatError(Exception):
    pass


class ChatUnavailable(ChatError):
    def __init__(self) -> None:
        super().__init__("the assistant cannot answer right now, please try again in a minute")


class ChatLimitReached(ChatError):
    pass
