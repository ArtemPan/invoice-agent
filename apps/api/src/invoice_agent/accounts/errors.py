class AccountError(Exception):
    pass


class NotAuthenticated(AccountError):
    def __init__(self) -> None:
        super().__init__("sign in or start a guest session to continue")


class InvalidCredentials(AccountError):
    def __init__(self) -> None:
        super().__init__("the email or password is not right")


class EmailTaken(AccountError):
    def __init__(self, email: str) -> None:
        super().__init__(f"an account for {email} already exists")


class TooManyAttempts(AccountError):
    def __init__(self, minutes: int) -> None:
        super().__init__(f"too many failed sign-ins for this email, try again in {minutes} minutes")
